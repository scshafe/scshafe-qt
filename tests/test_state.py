"""State and bindings: an app's binding survives the user (README, "State and bindings").

- Form values (a slider's value, a radio button's checked, a search field's text) are
  the control's, as in Qt: the pointer and the keys change them through Qt's own paths,
  so a binding stays and the control follows its source again when the source changes.
- The level meter's pin is the app's, as a waveform's trim is: the user's moves only
  emit pinMoved(level), and the app writes it back (or a level of its own).
- The shell's panes and a banner's `open` are asked for first: a handler that writes
  the request to the source keeps the binding; unanswered, the component sets the
  property itself, as before 0.10.1.
"""

from __future__ import annotations

import pytest
from conftest import find, spy, window_scene
from PySide6.QtCore import QMetaObject, QPoint, Qt
from PySide6.QtTest import QTest

LEFT = Qt.MouseButton.LeftButton
NONE = Qt.KeyboardModifier.NoModifier


def key(window, k, modifier=NONE) -> None:
    QTest.keyClick(window, k, modifier)


def centre(item) -> QPoint:
    return item.mapToScene(item.boundingRect().center()).toPoint()


# ---- form values: Qt's paths keep the binding -----------------------------------


@pytest.mark.parametrize("step", ["", "stepSize: 2"])
def test_slider_keys_keep_a_binding_on_value(engine, qtbot, step):
    window = window_scene(
        engine, qtbot,
        'QtObject { id: player; objectName: "player"; property real position: 10 }\n'
        'SuiSlider { objectName: "s"; x: 20; y: 20; width: 300; label: "Position"; from: 0; to: 100;'
        f" value: player.position; {step} }}",
    )
    slider, player = find(window, "s"), find(window, "player")
    moved = spy(slider, "moved()")
    stride = 2 if step else 1  # stepSize, else 1 % of the range
    slider.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    for k, expected in [(Qt.Key.Key_Right, 10 + stride), (Qt.Key.Key_PageUp, 10 + 11 * stride),
                        (Qt.Key.Key_End, 100), (Qt.Key.Key_Home, 0), (Qt.Key.Key_Left, 0)]:
        key(window, k)
        assert slider.property("value") == pytest.approx(expected), k
    assert moved.count() == 4  # Left at the start changes nothing
    assert slider.property("stepSize") == (2 if step else 0)  # put back after each key
    player.setProperty("position", 42)
    assert slider.property("value") == pytest.approx(42)  # the binding is still there
    window.close()


@pytest.mark.parametrize(("step", "decimals", "text"), [
    (0.5, 1, "0.5"), (0.25, 2, "0.25"), (2.5, 1, "2.5"), (0.1, 1, "0.1"), (5, 0, "5"),
    (0.05, 2, "0.05"), (1e-7, 7, "0.0000001"), (1 / 3, 2, "0.33"),
])
def test_slider_decimals_follow_the_step(engine, qtbot, step, decimals, text):
    window = window_scene(
        engine, qtbot,
        f'SuiSlider {{ objectName: "s"; label: "Mix"; from: 0; to: 10; stepSize: {step!r}; value: {step!r} }}',
    )
    slider = find(window, "s")
    assert slider.property("decimals") == decimals
    assert slider.property("valueText") == text
    window.close()


def test_radio_arrows_keep_a_binding_on_checked(engine, qtbot):
    window = window_scene(
        engine, qtbot,
        'QtObject { id: settings; objectName: "settings"; property real rate: 44.1 }\n'
        'Column { x: 20; y: 20\n'
        '    SuiRadioButton { objectName: "r0"; text: "44.1 kHz"; checked: settings.rate === 44.1 }\n'
        '    SuiRadioButton { objectName: "r1"; text: "48 kHz"; checked: settings.rate === 48 }\n'
        '}',
    )
    r0, r1, settings = find(window, "r0"), find(window, "r1"), find(window, "settings")
    toggled = spy(r1, "toggled()")
    r0.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    key(window, Qt.Key.Key_Down)
    assert r1.hasActiveFocus() and r1.property("checked") is True and r0.property("checked") is False
    assert toggled.count() == 1
    settings.setProperty("rate", 48)
    settings.setProperty("rate", 44.1)  # both bindings are still there
    assert r0.property("checked") is True and r1.property("checked") is False
    window.close()


@pytest.mark.parametrize("how", ["escape", "button"])
def test_clearing_the_search_is_an_edit_and_keeps_a_binding(engine, qtbot, how):
    window = window_scene(
        engine, qtbot,
        'QtObject { id: library; objectName: "library"; property string query: "ada" }\n'
        'SuiSearchField { objectName: "search"; x: 20; y: 20; width: 240; text: library.query }',
    )
    search, library = find(window, "search"), find(window, "library")
    edited, cleared = spy(search, "textEdited()"), spy(search, "cleared()")
    search.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    if how == "escape":
        key(window, Qt.Key.Key_Escape)
    else:
        QTest.mouseClick(window, LEFT, NONE, centre(find(window, "clearButton")))
    assert search.property("text") == ""
    # textEdited() first (onTextEdited: library.setSearch(text) sees ""), then cleared().
    assert edited.count() == 1 and cleared.count() == 1
    library.setProperty("query", "grace")
    assert search.property("text") == "grace"  # the binding is still there
    window.close()


def test_the_list_header_forwards_the_clearing_edit(engine, qtbot):
    window = window_scene(engine, qtbot, 'SuiListHeader { objectName: "h"; width: 360; text: "ada" }')
    header = find(window, "h")
    edited = spy(header, "textEdited()")
    find(window, "listSearch").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    key(window, Qt.Key.Key_Escape)
    assert header.property("text") == "" and edited.count() == 1
    window.close()


# ---- the shell and the banner: asked first, applied when unanswered -------------

SHELL = """
QtObject { id: state; objectName: "state"; property bool sidebar: true; property bool inspector: true }
SuiAppShell { objectName: "shell"; anchors.fill: parent; sidebarHideable: true; sidebarShortcut: "Ctrl+Shift+S"
    %s
    sidebar: Item { SuiButton { text: "Side" } }
    content: Item { objectName: "main"; SuiButton { text: "Main" } }
    inspector: Item { SuiButton { text: "Inspect" } }
}
"""
ANSWERED = """
    sidebarOpen: state.sidebar
    inspectorOpen: state.inspector
    onSidebarOpenRequested: (open) => state.sidebar = open
    onInspectorOpenRequested: (open) => state.inspector = open
"""


def shell_scene(engine, qtbot, body: str):
    engine.singletonInstance("Scshafe.Ui", "SuiTheme").setProperty("reducedMotion", True)
    window = window_scene(engine, qtbot, SHELL % body, 1000, 400)
    return window, find(window, "shell"), find(window, "state")


def test_the_shell_asks_and_an_answer_keeps_the_binding(engine, qtbot):
    window, shell, state = shell_scene(engine, qtbot, ANSWERED)
    side, insp = spy(shell, "sidebarOpenRequested(bool)"), spy(shell, "inspectorOpenRequested(bool)")
    # Enter on a splitter.
    find(window, "inspectorHandle").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    key(window, Qt.Key.Key_Return)
    assert insp.count() == 1 and insp.at(0)[0] is False
    assert state.property("inspector") is False and shell.property("inspectorOpen") is False
    state.setProperty("inspector", True)
    assert shell.property("inspectorOpen") is True  # the binding is still there
    # The pin.
    QTest.mouseClick(window, LEFT, NONE, centre(find(window, "sidebarPin")))
    assert side.count() == 1 and side.at(0)[0] is False
    assert state.property("sidebar") is False and shell.property("sidebarOpen") is False
    assert find(window, "sidebarPin").property("checked") is False
    # The shortcut, then the app's own call.
    key(window, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert state.property("sidebar") is True and shell.property("sidebarOpen") is True
    QMetaObject.invokeMethod(shell, "toggleInspector")
    assert state.property("inspector") is False and shell.property("inspectorOpen") is False
    state.setProperty("sidebar", False)
    state.setProperty("inspector", True)
    assert shell.property("sidebarOpen") is False and shell.property("inspectorOpen") is True
    assert find(window, "sidebarPin").property("checked") is False
    window.close()


def test_the_shell_sets_an_unanswered_request_itself(engine, qtbot):
    window, shell, _ = shell_scene(engine, qtbot, "")
    insp = spy(shell, "inspectorOpenRequested(bool)")
    find(window, "inspectorHandle").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    key(window, Qt.Key.Key_Return)
    assert insp.count() == 1 and shell.property("inspectorOpen") is False
    QTest.mouseClick(window, LEFT, NONE, centre(find(window, "sidebarPin")))
    assert shell.property("sidebarOpen") is False
    window.close()


def test_a_binding_element_on_the_shell_keeps_working(engine, qtbot):
    """voice-lab's pattern: `Binding on sidebarOpen` plus onSidebarOpenChanged writing back."""
    window, shell, state = shell_scene(
        engine, qtbot,
        "Binding on sidebarOpen { value: state.sidebar }\n"
        "    onSidebarOpenChanged: state.sidebar = sidebarOpen",
    )
    QTest.mouseClick(window, LEFT, NONE, centre(find(window, "sidebarPin")))
    assert shell.property("sidebarOpen") is False and state.property("sidebar") is False
    state.setProperty("sidebar", True)
    assert shell.property("sidebarOpen") is True
    window.close()


@pytest.mark.parametrize("answered", [True, False])
def test_the_banner_asks_before_it_hides(engine, qtbot, answered):
    handler = "onDismissed: job.failed = false" if answered else ""
    window = window_scene(
        engine, qtbot,
        'QtObject { id: job; objectName: "job"; property bool failed: true }\n'
        f'SuiBanner {{ objectName: "banner"; width: 400; tone: "danger"; text: "Upload failed."; dismissible: true;'
        f" open: job.failed; {handler} }}",
    )
    banner, job = find(window, "banner"), find(window, "job")
    QMetaObject.invokeMethod(banner, "dismiss")
    assert banner.property("open") is False and not banner.isVisible()
    job.setProperty("failed", False)
    job.setProperty("failed", True)  # the next failure shows it again only while the binding stays
    assert banner.property("open") is answered
    window.close()


# ---- the meter's pin: the app's -------------------------------------------------

METER = """
QtObject { id: settings; objectName: "settings"; property real gate: -40 }
SuiLevelMeter { objectName: "m"; x: 20; y: 20; width: 340; label: "Input"; level: -30
    pinnedLevel: settings.gate; pinEditable: true; %s }
"""


def test_the_meter_asks_and_an_answer_keeps_the_binding(engine, qtbot):
    window = window_scene(engine, qtbot, METER % "onPinMoved: (level) => settings.gate = Math.round(level)")
    meter, settings = find(window, "m"), find(window, "settings")
    moved = spy(meter, "pinMoved(double)")
    find(window, "pin").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    key(window, Qt.Key.Key_Right)
    assert moved.count() == 1 and settings.property("gate") == -39 and meter.property("pinnedLevel") == -39
    bar = find(window, "bar")
    target = bar.mapToScene(bar.boundingRect().topLeft()).toPoint() + QPoint(int(bar.width() * 0.75), 4)
    QTest.mouseClick(window, LEFT, NONE, target)
    assert settings.property("gate") == -15 and meter.property("pinnedLevel") == -15  # the app's own (rounded) level
    settings.setProperty("gate", -50)
    assert meter.property("pinnedLevel") == -50  # the binding is still there
    window.close()


def test_the_meter_pin_is_the_apps(engine, qtbot):
    """Unanswered, a move asks and changes nothing: the meter never sets pinnedLevel."""
    window = window_scene(engine, qtbot, METER % "")
    meter = find(window, "m")
    moved = spy(meter, "pinMoved(double)")
    find(window, "pin").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    key(window, Qt.Key.Key_Right)
    assert moved.count() == 1 and moved.at(0)[0] == pytest.approx(-39)
    assert meter.property("pinnedLevel") == -40
    marker = find(window, "pinMarker")
    x = marker.mapToScene(marker.boundingRect().center()).x()
    bar = find(window, "bar")
    QTest.mouseClick(window, LEFT, NONE, bar.mapToScene(bar.boundingRect().topLeft()).toPoint() + QPoint(int(bar.width() * 0.75), 4))
    assert moved.count() >= 2 and moved.at(moved.count() - 1)[0] == pytest.approx(-15, abs=0.5)
    assert meter.property("pinnedLevel") == -40
    assert marker.mapToScene(marker.boundingRect().center()).x() == pytest.approx(x)  # it stays where the app has it
    window.close()
