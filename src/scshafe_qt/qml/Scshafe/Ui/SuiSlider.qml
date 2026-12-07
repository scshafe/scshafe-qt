// SuiSlider: choose a number in a range by dragging or with the keys.
//
//     SuiSlider { label: "Input gain"; from: -24; to: 24; stepSize: 0.5; value: 6; unit: "dB"; showValue: true }
//     SuiSlider { label: "Mix"; orientation: Qt.Vertical; height: 120 }
//
// Qt's Slider: `from`, `to`, `value`, `stepSize`, `snapMode`, `live`,
// `orientation`, `moved()` (every user change: pointer or keys; prefer it to
// onValueChanged for writing back) and `pressed`.
// Keyboard: arrows move one step (`stepSize`, else 1 % of the range),
// PageUp/PageDown ten, Home/End to `from`/`to`; Right/Up increase.
// `value` is the slider's, as in Qt: the pointer and the keys set it (through
// Qt's own increase() / decrease()), so a binding such as `value: player.position`
// survives them and the slider follows its source again when the source changes.
// `valueText` (the value with `decimals` and `unit`; bind it to show something
// else) is drawn beside the track when `showValue` (in `valueWidth`), and is
// the accessible description. Accessible: Slider named by `label`, with Qt's value interface.
import QtQuick
import QtQuick.Templates as T

T.Slider {
    id: control

    property string label: ""
    property string unit: ""
    property bool showValue: false
    // Digits after the point: as many as stepSize has (0.5 -> 1, 0.25 -> 2, 2.5 -> 1),
    // else from the range.
    property int decimals: stepSize > 0 ? _decimalsOf(stepSize)
                                        : Math.abs(to - from) <= 1 ? 2 : Math.abs(to - from) <= 10 ? 1 : 0
    property string valueText: _format(value)
    // Room for valueText beside the track: the wider of the two ends (digits are
    // tabular), so the track does not move as the value changes. Set it when
    // valueText is bound to something wider.
    property real valueWidth: Math.ceil(Math.max(valueMetrics.advanceWidth(_format(from)),
                                                 valueMetrics.advanceWidth(_format(to))))

    readonly property bool _hot: (hovered || visualFocus || pressed) && enabled
    readonly property real _inset: SuiTheme.sliderHandleSize / 2  // a handle centre's travel ends
    readonly property real _keyStep: stepSize > 0 ? stepSize : Math.abs(to - from) / 100
    readonly property real _valueWidth: showValue ? valueWidth + SuiTheme.spaceSm : 0

    function _format(v) {
        const n = Number(v).toFixed(decimals)
        return unit !== "" ? n + " " + unit : n
    }
    function _decimalsOf(step) {
        for (let d = 0; d <= 10; d++) {
            const scaled = step * Math.pow(10, d)
            if (Math.round(scaled) >= 1 && Math.abs(scaled - Math.round(scaled)) < 1e-6)
                return d
        }
        return Math.max(0, Math.ceil(-Math.log10(step) - 1e-9)) + 1  // 1/3 and the like: two digits
    }
    // A key's change by `delta`, through Qt's increase() / decrease() as the pointer's goes
    // through Qt: an assignment from here would replace an app's binding on `value`. Qt steps
    // by stepSize, so a different step is set for the one call and put back (an app's binding
    // on stepSize itself would not survive that; a literal stepSize is unaffected).
    function _stepBy(delta) {
        if (delta === 0 || !isFinite(delta))
            return
        const before = value
        const saved = stepSize
        if (Math.abs(delta) !== saved)
            stepSize = Math.abs(delta)
        if (delta > 0)
            increase()
        else
            decrease()
        if (stepSize !== saved)
            stepSize = saved
        if (value !== before)
            moved()
    }
    // To an end: a step past it, which Qt clamps to the end exactly.
    function _stepTo(end) {
        _stepBy(end === value ? 0 : (end > value ? 1 : -1) * (Math.abs(to - from) + 1))
    }

    implicitWidth: Math.max(implicitBackgroundWidth + leftInset + rightInset,
                            implicitHandleWidth + leftPadding + rightPadding)
    implicitHeight: Math.max(implicitBackgroundHeight + topInset + bottomInset,
                             implicitHandleHeight + topPadding + bottomPadding)
    // The handle travels inside the available area (Qt maps pointer positions so:
    // its centre runs from half a handle in to half a handle from the end), and
    // the track runs between those two centres. The value text takes the room
    // after the track. (Side paddings must not read `padding`: T.Control then
    // reports a binding loop.)
    leftPadding: 0
    topPadding: 0
    rightPadding: horizontal ? _valueWidth : 0
    bottomPadding: horizontal ? 0 : (showValue ? valueLabel.implicitHeight + SuiTheme.spaceXs : 0)
    focusPolicy: Qt.StrongFocus
    hoverEnabled: true
    opacity: enabled ? 1 : SuiTheme.disabledOpacity
    font.pixelSize: SuiTheme.fontSizeMd

    Accessible.role: Accessible.Slider
    Accessible.name: label
    Accessible.description: valueText

    Component.onCompleted: {
        if (label === "")
            console.warn("SuiSlider has no label (its accessible name)")
    }

    Keys.onPressed: (event) => {
        if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
            return
        const up = from <= to ? 1 : -1
        switch (event.key) {
        case Qt.Key_Right: case Qt.Key_Up: _stepBy(up * _keyStep); break
        case Qt.Key_Left: case Qt.Key_Down: _stepBy(-up * _keyStep); break
        case Qt.Key_PageUp: _stepBy(up * 10 * _keyStep); break
        case Qt.Key_PageDown: _stepBy(-up * 10 * _keyStep); break
        case Qt.Key_Home: _stepTo(from); break
        case Qt.Key_End: _stepTo(to); break
        default: return
        }
        event.accepted = true
    }

    FontMetrics { id: valueMetrics; font: valueLabel.font }

    background: Item {
        objectName: "background"
        implicitWidth: control.horizontal ? 200 : SuiTheme.sliderHandleSize
        implicitHeight: control.horizontal ? SuiTheme.sliderHandleSize : 200
        x: control.leftPadding
        y: control.topPadding
        width: control.availableWidth
        height: control.availableHeight

        Rectangle {
            objectName: "track"
            x: control.horizontal ? control._inset : (parent.width - width) / 2
            y: control.horizontal ? (parent.height - height) / 2 : control._inset
            width: control.horizontal ? parent.width - 2 * control._inset : SuiTheme.sliderTrackHeight
            height: control.horizontal ? SuiTheme.sliderTrackHeight : parent.height - 2 * control._inset
            radius: SuiTheme.sliderTrackHeight / 2
            color: SuiTheme.borderStrong

            Rectangle {
                objectName: "fill"
                x: 0
                y: control.horizontal ? 0 : parent.height - height
                width: control.horizontal ? control.visualPosition * parent.width : parent.width
                height: control.horizontal ? parent.height : (1 - control.visualPosition) * parent.height
                radius: parent.radius
                color: control._hot ? SuiTheme.accentHover : SuiTheme.accent
            }
        }
    }

    handle: Rectangle {
        objectName: "handle"
        x: control.leftPadding + (control.horizontal ? control.visualPosition * (control.availableWidth - width)
                                                     : (control.availableWidth - width) / 2)
        y: control.topPadding + (control.horizontal ? (control.availableHeight - height) / 2
                                                    : control.visualPosition * (control.availableHeight - height))
        implicitWidth: SuiTheme.sliderHandleSize
        implicitHeight: SuiTheme.sliderHandleSize
        radius: width / 2
        color: SuiTheme.panel
        border.width: SuiTheme.focusRingWidth
        border.color: control._hot ? SuiTheme.accentHover : SuiTheme.accent
        Behavior on border.color { ColorAnimation { duration: SuiTheme.duration } }

        SuiFocusRing { targetRadius: width / 2; visible: control.visualFocus }
    }

    SuiText {
        id: valueLabel
        objectName: "valueText"
        visible: control.showValue
        x: control.horizontal ? control.width - control._valueWidth + SuiTheme.spaceSm : (control.width - width) / 2
        y: control.horizontal ? (control.height - height) / 2 : control.height - height
        text: control.valueText
        tabular: true
        Accessible.ignored: true
    }
}
