// QtQuickTest suites for the Q1 components (run by tests/qml_runner.py, which
// tests/test_qml.py drives under pytest): keyboard behaviour, accessibility
// and theme bindings, from QML.
import QtQuick
import QtTest
import Scshafe.Ui

Item {
    id: root
    width: 900
    height: 740

    ListModel {
        id: messages
        ListElement { sender: "Ada"; subject: "Engines"; time: "09:41"; unread: true }
        ListElement { sender: "Grace"; subject: "Relays"; time: "09:12"; unread: false }
        ListElement { sender: "Alan"; subject: "Machines"; time: "08:00"; unread: false }
    }

    Column {
        x: 10
        y: 10
        spacing: 8

        SuiSearchField { id: search; width: 240 }
        SuiListHeader {
            id: listHeader
            width: 300
            focusShortcut: "Ctrl+Shift+F"
            filters: [{ key: "a", text: "Missing", section: "Show", exclusive: true },
                      { key: "b", text: "Kept", section: "Show", exclusive: true }, { key: "c", text: "Long" }]
        }
        SuiIconButton { id: iconButton; label: "Dismiss"; icon.name: "close" }
        SuiInfoTip { id: infoTip; title: "Trim"; text: "Keep <b>part</b> of the take." }
        SuiChip { id: chip; text: "Receipts"; tone: "bucket1" }
        SuiText { id: heading; text: "Recordings"; variant: "title" }
        SuiSidebarList {
            id: sidebar
            width: 220
            height: 120
            label: "Mailboxes"
            selectedIndex: 0
            model: [
                { text: "Unsorted", iconName: "inbox", count: 12, status: "ok" },
                { text: "Receipts", iconName: "tag", count: 3, status: "held" }
            ]
        }
        SuiList {
            id: list
            width: 300
            height: 160
            label: "Messages"
            model: messages
            delegate: SuiListRow {
                width: ListView.view.width
                title: model.sender
                subtitle: model.subject
                meta: model.time
                unread: model.unread
            }
        }
        SuiTrail {
            id: trail
            width: 300
            steps: [ { title: "Rules", outcome: "no match" }, { title: "Model", outcome: "Receipts", warning: true } ]
        }
    }

    SuiAppShell {
        id: shell
        x: 400
        width: 500
        height: 300
        sidebarWidth: 160
        inspectorWidth: 240
        contentMinWidth: 60
        sidebar: Item {}
        content: Item {}
        inspector: Item {}
    }

    SuiButton { id: opener; x: 400; y: 320; text: "Open"; onClicked: dialog.open() }

    Column {
        x: 560
        y: 320
        spacing: 4
        SuiCheckBox { id: check; text: "Normalise"; description: "Every take to -23 LUFS" }
        SuiSwitch { id: monitor; text: "Monitor input" }
        Column {
            SuiRadioButton { id: rate0; text: "16 kHz" }
            SuiRadioButton { id: rate1; text: "48 kHz"; checked: true }
        }
        SuiSelect { id: select; label: "Input"; model: ["Desk microphone", "Headset", "Line in"] }
        SuiSlider { id: gain; label: "Gain"; from: -24; to: 24; stepSize: 0.5; unit: "dB"; showValue: true }
        SuiProgressBar { id: progress; width: 300; label: "Exporting"; from: 0; to: 12; value: 3; cancellable: true }
        SuiLevelMeter { id: meter; width: 300; label: "Input"; level: -30; pinnedLevel: -20; pinEditable: true
                         onPinMoved: (level) => pinnedLevel = level }
    }
    SuiDialog {
        id: dialog
        title: "Confirm"
        SuiTextField { id: dialogField; width: 200; label: "Note" }
        actions: [ SuiButton { id: dialogOk; text: "OK"; onClicked: dialog.accept() } ]
    }
    SuiTable {
        id: table
        x: 10
        y: 470
        width: 360
        height: 120
        label: "Takes"
        selectionMode: "multiple"
        columns: [{ key: "name", title: "Take" }, { key: "score", title: "Score", align: "right" }]
        rows: [{ name: "c", score: 3 }, { name: "a", score: 10 }, { name: "b", score: 2 }]
    }
    SuiChart {
        id: chart
        x: 380
        y: 470
        width: 260
        height: 120
        label: "Pitch"
        xLabel: "t"
        series: [{ name: "F0", x: [0, 1, 2], y: [100, 150, 125] }]
    }
    SuiHistogram {
        id: histogram
        x: 640
        y: 470
        width: 260
        height: 120
        label: "Durations"
        values: [1, 2, 2, 3, 3, 3]
        binWidth: 1
    }
    SuiWaveform {
        id: wave
        x: 10
        y: 600
        width: 600
        height: 120
        label: "Take 12"
        bins: [-0.2, 0.3, -0.8, 0.7, -0.5, 0.6, -0.1, 0.2]
        frameCount: 96000
        trimStart: 12000
        trimEnd: 84000
        playhead: 48000
    }
    SuiToastHost { id: toasts; anchors.fill: parent }

    SignalSpy { id: nextSpy; target: list; signalName: "nextRequested" }
    SignalSpy { id: activatedSpy; target: list; signalName: "activated" }
    SignalSpy { id: sidebarSpy; target: sidebar; signalName: "activated" }
    SignalSpy { id: hookSpy; target: search; signalName: "focusRequested" }
    SignalSpy { id: rejectedSpy; target: dialog; signalName: "rejected" }
    SignalSpy { id: toggledSpy; target: rate0; signalName: "toggled" }
    SignalSpy { id: activatedSelectSpy; target: select; signalName: "activated" }
    SignalSpy { id: movedSpy; target: gain; signalName: "moved" }
    SignalSpy { id: cancelSpy; target: progress; signalName: "cancelRequested" }
    SignalSpy { id: pinSpy; target: meter; signalName: "pinMoved" }
    SignalSpy { id: tableSpy; target: table; signalName: "activated" }
    SignalSpy { id: seekSpy; target: wave; signalName: "seekRequested" }
    SignalSpy { id: trimSpy; target: wave; signalName: "trimChanged" }
    SignalSpy { id: playSpy; target: wave; signalName: "playRequested" }
    SignalSpy { id: filterSpy; target: listHeader; signalName: "filterToggled" }

    TestCase {
        name: "SuiComponents"
        when: windowShown

        function init() {
            SuiTheme.mode = "light"
            SuiTheme.reducedMotion = true
            for (const spy of [nextSpy, activatedSpy, sidebarSpy, hookSpy, rejectedSpy, toggledSpy,
                               activatedSelectSpy, movedSpy, cancelSpy, pinSpy, tableSpy, seekSpy, trimSpy, playSpy, filterSpy])
                spy.clear()
            root.forceActiveFocus(Qt.OtherFocusReason)
        }
        function cleanup() {
            dialog.close()
            toasts.clear()
            SuiTheme.mode = "system"
            SuiTheme.reducedMotion = false
        }

        function test_icon_button_is_named() {
            compare(iconButton.Accessible.name, "Dismiss")
            compare(iconButton.Accessible.role, Accessible.Button)
            iconButton.forceActiveFocus(Qt.TabFocusReason)
            verify(findChild(iconButton, "focusRing").visible)
        }

        function test_info_tip_keys_and_description() {
            compare(infoTip.Accessible.role, Accessible.Button)
            compare(infoTip.Accessible.name, "About Trim")
            compare(infoTip.Accessible.description, "Trim. Keep part of the take.")
            infoTip.forceActiveFocus(Qt.TabFocusReason)
            verify(findChild(infoTip, "focusRing").visible)
            keyClick(Qt.Key_Space)
            verify(infoTip.opened)
            verify(infoTip.activeFocus)  // the popover never takes focus
            keyClick(Qt.Key_Escape)
            verify(!infoTip.opened)
            mouseClick(infoTip)
            verify(infoTip.opened)
            infoTip.close()
        }

        function test_chip_follows_the_theme() {
            const label = findChild(chip, "label")
            compare(label.color, SuiTheme.bucket1Text)
            const light = String(label.color)  // a copy: value-type reads are live references
            SuiTheme.mode = "dark"
            verify(String(label.color) !== light)
            compare(label.color, SuiTheme.bucket1Text)
        }

        function test_text_variant_tone_and_theme() {
            compare(heading.font.pixelSize, SuiTheme.fontSize2xl)
            compare(heading.font.weight, SuiTheme.fontWeightStrong)
            compare(heading.color, SuiTheme.textStrong)
            compare(heading.Accessible.role, Accessible.Heading)
            heading.variant = "label"
            compare(heading.font.pixelSize, SuiTheme.fontSizeSm)
            compare(heading.font.capitalization, Font.AllUppercase)
            compare(heading.color, SuiTheme.muted)
            compare(heading.Accessible.role, Accessible.StaticText)
            compare(heading.Accessible.name, "Recordings")
            heading.tone = "danger"
            compare(heading.color, SuiTheme.toneRedText)
            const light = String(heading.color)
            SuiTheme.mode = "dark"
            verify(String(heading.color) !== light)
            compare(heading.color, SuiTheme.toneRedText)
            heading.variant = "title"
            heading.tone = ""
        }

        function test_checkbox_and_switch() {
            check.forceActiveFocus(Qt.TabFocusReason)
            verify(findChild(check, "focusRing").visible)
            keyClick(Qt.Key_Space)
            verify(check.checked)
            compare(findChild(check, "box").color, SuiTheme.accentHover)  // focused: the hover accent
            verify(findChild(check, "checkMark").visible)
            compare(check.Accessible.description, "Every take to -23 LUFS")
            check.checked = false
            monitor.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Space)
            verify(monitor.checked)
            const thumb = findChild(monitor, "thumb")
            compare(thumb.x, findChild(monitor, "track").width - thumb.width - thumb.inset)  // reduced motion: there
            monitor.checked = false
        }

        function test_radio_group_arrows() {
            rate1.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Down)  // wraps to the first
            verify(rate0.checked && rate0.activeFocus && !rate1.checked)
            compare(toggledSpy.count, 1)
            verify(rate0._tabStop && !rate1._tabStop)
            keyClick(Qt.Key_Up)
            verify(rate1.checked)
        }

        function test_select_keys() {
            select.currentIndex = 0
            select.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Down)  // closed: moves the choice
            compare(select.currentText, "Headset")
            compare(activatedSelectSpy.count, 1)
            compare(select.Accessible.name, "Input")
            compare(select.Accessible.description, "Headset")
            keyClick(Qt.Key_Space)
            tryCompare(select.popup, "opened", true)
            keyClick(Qt.Key_Down)
            keyClick(Qt.Key_Return)
            tryCompare(select.popup, "visible", false)
            compare(select.currentText, "Line in")
        }

        function test_slider_keys() {
            gain.value = 0
            gain.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Right)
            compare(gain.value, 0.5)
            keyClick(Qt.Key_PageUp)
            compare(gain.value, 5.5)
            keyClick(Qt.Key_End)
            compare(gain.value, 24)
            compare(gain.valueText, "24.0 dB")
            compare(movedSpy.count, 3)
            compare(gain.Accessible.role, Accessible.Slider)
        }

        function test_progress_and_cancel() {
            const fill = findChild(progress, "fill")
            compare(fill.width, findChild(progress, "track").width / 4)  // reduced motion: no slide
            compare(progress.valueText, "25 %")
            compare(progress.Accessible.role, Accessible.ProgressBar)
            compare(progress.Accessible.name, "Exporting")
            const cancel = findChild(progress, "cancelButton")
            compare(cancel.Accessible.name, "Cancel Exporting")
            cancel.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Space)
            compare(cancelSpy.count, 1)
            progress.tone = "danger"
            compare(fill.color, SuiTheme.toneRed)
            progress.tone = "accent"
        }

        function test_level_meter() {
            meter.reset()
            meter.level = -6
            meter.level = -24
            compare(meter.peak, -6)
            compare(findChild(meter, "levelFill").width, findChild(meter, "bar").width * 0.6)
            compare(findChild(meter, "peakMarker").color, SuiTheme.toneYellow)
            verify(!meter.clipped)
            meter.level = 0
            verify(meter.clipped)
            meter.reset()
            verify(!meter.clipped)
            const pin = findChild(meter, "pin")
            pin.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Right)
            compare(meter.pinnedLevel, -19)
            compare(pinSpy.count, 1)
            compare(pinSpy.signalArguments[0][0], -19)
            compare(meter.Accessible.role, Accessible.ProgressBar)
            compare(pin.Accessible.role, Accessible.Slider)
            meter.pinnedLevel = -20
        }

        function test_table_sort_keys_and_selection() {
            table.sortBy("score")
            compare(table.cellText(table._order[0], "name"), "b")  // 2 < 3 < 10: numbers compare as numbers
            table.sortBy("score")
            compare(table.sortOrder, Qt.DescendingOrder)
            compare(table.cellText(table._order[0], "name"), "a")
            const body = findChild(table, "body")
            body.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Down)
            compare(table.currentRow, 1)  // "a", first when descending
            keyClick(Qt.Key_Down, Qt.ShiftModifier)
            compare(table.selectedRows, [0, 1])
            keyClick(Qt.Key_Return)
            compare(tableSpy.count, 1)
            compare(tableSpy.signalArguments[0][0], 0)
            compare(table.Accessible.role, Accessible.Table)
            table.clearSelection()
            table.sortKey = ""
        }

        function test_chart_keyboard_readout() {
            chart.forceActiveFocus(Qt.TabFocusReason)
            verify(chart.visualFocus)
            keyClick(Qt.Key_Right)
            compare(chart.inspectedX, 0)
            keyClick(Qt.Key_Right)
            compare(chart.readoutText, "t: 1.00, F0 150.0")
            keyClick(Qt.Key_Escape)
            verify(isNaN(chart.inspectedX))
            compare(chart.Accessible.role, Accessible.Chart)
        }

        function test_waveform_keys_trim_and_play() {
            wave.forceActiveFocus(Qt.TabFocusReason)
            verify(findChild(findChild(wave, "waveformBackground"), "focusRing").visible)
            keyClick(Qt.Key_Right)  // from the playhead, a tenth of a second
            keyClick(Qt.Key_Home)
            compare(seekSpy.count, 2)
            compare(seekSpy.signalArguments[0][0], 52800)
            compare(seekSpy.signalArguments[1][0], 12000)
            const start = findChild(wave, "trimStartHandle")
            start.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Right)
            compare(trimSpy.count, 1)
            compare(trimSpy.signalArguments[0][0], 16800)
            compare(trimSpy.signalArguments[0][1], 84000)
            compare(wave.trimStart, 12000)  // controlled: never assigned
            mouseDoubleClickSequence(wave, wave.xAt(48000), 60)
            compare(playSpy.count, 1)
            compare(playSpy.signalArguments[0][0], 48000)
            compare(wave.Accessible.role, Accessible.Slider)
            compare(wave.Accessible.description, "kept 0.25 to 1.75 of 2.00 seconds")
        }

        function test_histogram_bins() {
            compare(histogram.bins.map(b => b.count), [1, 2, 3])
            compare(histogram.bins[2].x0, 3)
            histogram.density = true
            compare(histogram.series[0].y[2], 0.5)
            histogram.density = false
        }

        function test_list_keys_and_hooks() {
            list.forceActiveFocus(Qt.TabFocusReason)
            list.currentIndex = 0
            keyClick(Qt.Key_J)
            keyClick(Qt.Key_Down)
            compare(nextSpy.count, 2)
            compare(list.currentIndex, 2)
            keyClick(Qt.Key_K)
            compare(list.currentIndex, 1)
            keyClick(Qt.Key_Return)
            compare(activatedSpy.count, 1)
            compare(activatedSpy.signalArguments[0][0], 1)
            compare(list.currentItem.Accessible.name, "Grace, Relays, 09:12")
        }

        function test_sidebar_enter_activates() {
            sidebar.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Down)
            keyClick(Qt.Key_Return)
            compare(sidebarSpy.count, 1)
            compare(sidebar.selectedIndex, 1)
            compare(sidebar.currentItem.Accessible.description, "3 items, held")
        }

        function test_list_header_filters_and_shortcut() {
            compare(listHeader.Accessible.role, Accessible.ToolBar)
            compare(listHeader.searchField.height, SuiTheme.controlHeightSm)
            opener.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_F, Qt.ControlModifier | Qt.ShiftModifier)
            verify(listHeader.searchField.activeFocus)
            listHeader.toggleFilter("a")
            listHeader.toggleFilter("b")  // exclusive: turns "a" off
            listHeader.toggleFilter("c")
            compare(listHeader.activeFilters, ["b", "c"])
            compare(filterSpy.count, 4)
            compare(filterSpy.signalArguments[1][0], "a")
            compare(filterSpy.signalArguments[1][1], false)
            verify(findChild(listHeader, "filterBadge").visible)
            listHeader.clearFilters()
            compare(listHeader.filterCount, 0)
            verify(!findChild(listHeader, "filterBadge").visible)
        }

        function test_slash_focuses_search() {
            opener.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Slash)
            compare(hookSpy.count, 1)
            verify(search.activeFocus)
            keyClick(Qt.Key_A)
            compare(search.text, "a")
            keyClick(Qt.Key_Escape)
            compare(search.text, "")
        }

        function test_shell_keyboard_resize() {
            const handle = findChild(shell, "sidebarHandle")
            handle.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Right)
            compare(shell.sidebarWidth, 160 + SuiTheme.splitterStep)
            keyClick(Qt.Key_Home)
            compare(shell.sidebarWidth, SuiTheme.sidebarMinWidth)
            shell.inspectorOpen = false
            compare(findChild(shell, "inspectorPane").width, 0)
            shell.inspectorOpen = true
            compare(findChild(shell, "inspectorPane").width, 240)
        }

        function test_shell_pin_and_shortcut() {
            shell.sidebarHideable = true
            shell.sidebarShortcut = "Ctrl+Shift+S"
            const pin = findChild(shell, "sidebarPin")
            verify(pin.visible)
            compare(pin.Accessible.role, Accessible.CheckBox)
            compare(pin.Accessible.name, "Pin sidebar")
            verify(pin.checked)
            mouseClick(pin)
            verify(!shell.sidebarOpen)
            verify(!pin.checked)
            compare(findChild(shell, "contentPane").x, 0)
            keyClick(Qt.Key_S, Qt.ControlModifier | Qt.ShiftModifier)
            verify(shell.sidebarOpen)
            verify(pin.checked)
            shell.sidebarShortcut = ""
            shell.sidebarHideable = false
        }

        function test_dialog_trap_escape_and_return() {
            opener.forceActiveFocus(Qt.TabFocusReason)
            keyClick(Qt.Key_Space)
            tryCompare(dialog, "opened", true)
            verify(dialogField.activeFocus)
            keyClick(Qt.Key_Tab)
            verify(dialogOk.activeFocus)
            keyClick(Qt.Key_Tab)
            verify(dialogField.activeFocus)  // wrapped: trapped inside
            keyClick(Qt.Key_Escape)
            tryCompare(dialog, "visible", false)
            compare(rejectedSpy.count, 1)
            verify(opener.activeFocus)
            verify(opener.visualFocus)
        }

        function test_toast_host() {
            const id = toasts.show("Sorted", { tone: "ok", timeout: 0 })
            compare(toasts.count, 1)
            verify(toasts.dismiss(id))
            compare(toasts.count, 0)
        }

        function test_trail_steps() {
            compare(trail.stepCount, 2)
            verify(findChild(trail, "warningMarker") !== null)
            compare(trail.Accessible.role, Accessible.List)
        }
    }
}
