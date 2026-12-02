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
function (event) {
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

    /* ---- events ------------------------------------------------------ */

    switch (event.type) {
        case 'start':
            var ports = event.ports || [];
            for (var i = 0; i < ports.length; i++) {
                values[ports[i].symbol] = ports[i].value;
                paint(ports[i].symbol, ports[i].value);
            }
            drawGraphs();
            break;

        case 'change':
            values[event.symbol] = event.value;
            paint(event.symbol, event.value);
            drawGraphs();
            break;

        default:
            break;
    }
}
