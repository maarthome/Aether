/* Aether MOD GUI behaviour.
 *
 * mod-ui evaluates this file as an expression, so it has to be a bare function
 * expression.  It receives 'start' once the icon is in the DOM and 'change'
 * whenever a control port moves, and uses those to paint the parts mod-ui does
 * not draw itself:
 *
 *   - the level fader fills and the arc around each knob;
 *   - the two filter response curves, computed from the live cutoff/gain/
 *     enable values with the same maths as the plugin's own GL shader
 *     (src/UI/aether_ui.cpp), so the Hz/dB axes under them describe real data.
 *
 * The knob pointers, the drag handling and the numeric read-outs are all
 * handled by mod-ui through the mod-role attributes in aether.html.
 */
function (event, funcs) {
    var icon = event.icon;
    if (!icon) {
        return;
    }

    var CUTOFF_MAX = 22000.0;

    var store = event.data || {};
    if (!store.aetherValues) {
        store.aetherValues = {};
    }
    var values = store.aetherValues;
    /* funcs.set_port_value is how a modgui script writes back to the host. */
    if (funcs) {
        store.aetherFuncs = funcs;
    }

    /* ---- control painting ------------------------------------------- */

    function fraction(el, value) {
        var min = parseFloat(el.attr('data-min'));
        var max = parseFloat(el.attr('data-max'));
        if (isNaN(min) || isNaN(max) || max === min) {
            return 0;
        }
        var f;
        if (el.attr('data-log') === '1' && min > 0 && max > 0) {
            var v = Math.max(value, min);
            f = (Math.log(v) - Math.log(min)) / (Math.log(max) - Math.log(min));
        } else {
            f = (value - min) / (max - min);
        }
        if (isNaN(f)) {
            return 0;
        }
        return Math.max(0, Math.min(1, f));
    }

    function paint(symbol, value) {
        if (!symbol || symbol.charAt(0) === ':') {
            return;
        }
        var el = icon.find('[data-symbol="' + symbol + '"]');
        if (!el.length) {
            return;
        }
        var f = fraction(el, value);
        if (el.hasClass('ae-fader')) {
            el.find('.ae-fader-fill').css('height', (f * 100).toFixed(2) + '%');
        } else if (el[0] && el[0].style && el[0].style.setProperty) {
            /* jQuery.css() cannot set custom properties on older versions. */
            el[0].style.setProperty('--ae-frac', f.toFixed(4));
        }
    }

    /* ---- filter response -------------------------------------------- */

    function lp6(f, cutoff) {
        var c = 2.0 * cutoff - 1.0;
        var a = c / (c + 1.0);
        var tmp = (a - 1.0) * (Math.PI * f);
        return 1.0 / Math.sqrt(1.0 + tmp * tmp);
    }

    function lowshelf(f, cutoff, gain) {
        if (cutoff >= 1.0) {
            return gain;
        }
        var sqrt2 = Math.SQRT2;
        var w = Math.PI * f;
        var K = Math.tan(Math.PI * cutoff / 2.0);
        var a0 = 1 + sqrt2 * K + K * K;
        var a1 = (-2 + 2 * K * K) / a0;
        var a2 = (1 - sqrt2 * K + K * K) / a0;
        var sqrt2G = Math.sqrt(2 * gain);
        var b0 = (1 + sqrt2G * K + gain * K * K) / a0;
        var b1 = (-2 + 2 * gain * K * K) / a0;
        var b2 = (1 - sqrt2G * K + gain * K * K) / a0;
        var cosw = Math.cos(w);
        var sinw = Math.sin(w);
        var sw2 = sinw * sinw;
        var n1 = b0 * (cosw * cosw - sw2) + b1 * cosw + b2;
        var n2 = 2 * b0 * cosw + b1;
        var d1 = 2 * cosw * cosw - 1 + a1 * cosw + a2;
        var d2 = 2 * cosw + a1;
        return Math.sqrt((n1 * n1 + sw2 * n2 * n2) / (d1 * d1 + sw2 * d2 * d2));
    }

    function responseDb(freq, filters) {
        var f = freq / CUTOFF_MAX;
        var g = 1.0;
        for (var i = 0; i < filters.length; i++) {
            var kind = filters[i][0];
            var enabled = values[filters[i][1]];
            if (!(enabled >= 0.5)) {
                continue;
            }
            var w = (values[filters[i][2]] || 0) / CUTOFF_MAX;
            var gainDb = filters[i][3] ? (values[filters[i][3]] || 0) : 0;
            var lin = Math.pow(10, gainDb / 20);
            if (kind === 'lp6') {
                g *= lp6(f, w);
            } else if (kind === 'hp6') {
                g *= lp6(w, f);
            } else if (kind === 'lowshelf') {
                g *= lowshelf(f, w, lin);
            } else if (kind === 'highshelf') {
                g *= lowshelf(w, f, lin);
            }
        }
        return 20 * Math.log10(Math.max(g, 1e-7));
    }

    function drawGraphs() {
        icon.find('.ae-graph').each(function () {
            var el = this;
            var curves;
            try {
                curves = JSON.parse(el.getAttribute('data-curves'));
            } catch (e) {
                return;
            }
            var paths = el.querySelectorAll('.ae-response');
            if (!paths.length) {
                return;
            }
            var fmin = parseFloat(el.getAttribute('data-fmin'));
            var fmax = parseFloat(el.getAttribute('data-fmax'));
            var dbmax = parseFloat(el.getAttribute('data-dbmax'));
            var dbmin = parseFloat(el.getAttribute('data-dbmin'));
            var w = parseFloat(el.getAttribute('data-w'));
            var h = parseFloat(el.getAttribute('data-h'));
            var span = Math.log(fmax / fmin);
            var n = 120;
            for (var c = 0; c < paths.length && c < curves.length; c++) {
                var d = '';
                for (var i = 0; i <= n; i++) {
                    var t = i / n;
                    var freq = fmin * Math.pow(fmax / fmin, t);
                    var x = w * Math.log(freq / fmin) / span;
                    var y = h * Math.min(1, Math.max(0,
                        (dbmax - responseDb(freq, curves[c])) / (dbmax - dbmin)));
                    d += (i ? ' L' : 'M') + x.toFixed(1) + ',' + y.toFixed(1);
                }
                paths[c].setAttribute('d', d);
            }
        });
    }

    /* ---- draggable filter handles ------------------------------------ */

    function num(el, name) {
        return parseFloat(el.getAttribute(name));
    }

    function clamp(v, lo, hi) {
        return Math.min(hi, Math.max(lo, v));
    }

    function placeHandles() {
        icon.find('.ae-graph').each(function () {
            var graph = this;
            var fmin = num(graph, 'data-fmin');
            var fmax = num(graph, 'data-fmax');
            var dbmax = num(graph, 'data-dbmax');
            var dbmin = num(graph, 'data-dbmin');
            var w = num(graph, 'data-w');
            var h = num(graph, 'data-h');
            var span = Math.log(fmax / fmin);
            var handles = graph.querySelectorAll('.ae-handle');

            for (var i = 0; i < handles.length; i++) {
                var el = handles[i];
                var cut = values[el.getAttribute('data-cut')];
                var gainSym = el.getAttribute('data-gain');
                var db = gainSym ? (values[gainSym] || 0) : 0;
                if (cut === undefined) {
                    continue;
                }
                var x = w * Math.log(Math.max(cut, fmin) / fmin) / span;
                var y = h * (dbmax - db) / (dbmax - dbmin);
                el.style.left = clamp(x, 0, w).toFixed(1) + 'px';
                el.style.top = clamp(y, 0, h).toFixed(1) + 'px';

                var on = values[el.getAttribute('data-enable')] >= 0.5;
                if (on) {
                    el.classList.add('on');
                } else {
                    el.classList.remove('on');
                }
            }
        });
    }

    function setPort(symbol, value) {
        values[symbol] = value;
        if (store.aetherFuncs && store.aetherFuncs.set_port_value) {
            store.aetherFuncs.set_port_value(symbol, value);
        }
        paint(symbol, value);
    }

    function bindHandles() {
        icon.find('.ae-graph').each(function () {
            var graph = this;
            var handles = graph.querySelectorAll('.ae-handle');
            for (var i = 0; i < handles.length; i++) {
                bindHandle(graph, handles[i]);
            }
        });
    }

    function bindHandle(graph, el) {
        if (el.getAttribute('data-bound')) {
            return;
        }
        el.setAttribute('data-bound', '1');

        var drag = null;

        el.addEventListener('pointerdown', function (ev) {
            var cutSym = el.getAttribute('data-cut');
            var gainSym = el.getAttribute('data-gain');

            if (ev.shiftKey) {
                /* Same as the native GUI: shift resets to the defaults. */
                setPort(cutSym, num(el, 'data-cut-default'));
                if (gainSym) {
                    setPort(gainSym, num(el, 'data-gain-default'));
                }
                refresh();
                ev.preventDefault();
                return;
            }

            drag = {
                x: ev.clientX,
                y: ev.clientY,
                cut: values[cutSym],
                gain: gainSym ? values[gainSym] : 0,
                w: num(graph, 'data-w'),
                h: num(graph, 'data-h'),
                span: Math.log(num(graph, 'data-fmax') / num(graph, 'data-fmin')),
                dbSpan: num(graph, 'data-dbmax') - num(graph, 'data-dbmin')
            };
            el.classList.add('dragging');
            if (el.setPointerCapture) {
                el.setPointerCapture(ev.pointerId);
            }
            ev.preventDefault();
        });

        el.addEventListener('pointermove', function (ev) {
            if (!drag) {
                return;
            }
            var fine = (ev.ctrlKey || ev.metaKey) ? 0.25 : 1;
            var cutSym = el.getAttribute('data-cut');
            var gainSym = el.getAttribute('data-gain');

            var dx = fine * (ev.clientX - drag.x) / drag.w;
            setPort(cutSym, clamp(drag.cut * Math.exp(drag.span * dx),
                                  num(el, 'data-cut-min'), num(el, 'data-cut-max')));

            if (gainSym) {
                var dy = fine * (drag.y - ev.clientY) / drag.h;
                setPort(gainSym, clamp(drag.gain + dy * drag.dbSpan,
                                       num(el, 'data-gain-min'), num(el, 'data-gain-max')));
            }
            refresh();
            ev.preventDefault();
        });

        function end(ev) {
            if (!drag) {
                return;
            }
            drag = null;
            el.classList.remove('dragging');
            if (el.releasePointerCapture && ev.pointerId !== undefined) {
                try { el.releasePointerCapture(ev.pointerId); } catch (e) { /* gone */ }
            }
        }
        el.addEventListener('pointerup', end);
        el.addEventListener('pointercancel', end);
    }

    function refresh() {
        drawGraphs();
        placeHandles();
    }

    /* ---- events ------------------------------------------------------ */

    switch (event.type) {
        case 'start':
            var ports = event.ports || [];
            for (var i = 0; i < ports.length; i++) {
                values[ports[i].symbol] = ports[i].value;
                paint(ports[i].symbol, ports[i].value);
            }
            bindHandles();
            refresh();
            break;

        case 'change':
            values[event.symbol] = event.value;
            paint(event.symbol, event.value);
            refresh();
            break;

        default:
            break;
    }
}
