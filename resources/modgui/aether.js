/* Aether MOD GUI behaviour.
 *
 * mod-ui evaluates this file as an expression, so it has to be a bare function
 * expression.  It receives 'start' once the icon is in the DOM and 'change'
 * whenever a control port moves, and uses those to paint the parts mod-ui does
 * not draw itself: the level fader fills and the arc around each knob.
 *
 * The knob pointers, the drag handling and the numeric read-outs are all
 * handled by mod-ui through the mod-role attributes in aether.html.
 */
function (event) {
    var icon = event.icon;
    if (!icon) {
        return;
    }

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

    switch (event.type) {
        case 'start':
            var ports = event.ports || [];
            for (var i = 0; i < ports.length; i++) {
                paint(ports[i].symbol, ports[i].value);
            }
            break;

        case 'change':
            paint(event.symbol, event.value);
            break;

        default:
            break;
    }
}
