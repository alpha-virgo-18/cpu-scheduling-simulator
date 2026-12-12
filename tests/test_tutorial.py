"""First-time guided tour: when it is offered, the overlay, every step, actions, resizing,
theme changes and replaying it."""
import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QRect, Qt
from PySide6.QtGui import QKeyEvent

from tests.conftest import TEST_PASSWORD


def settle(qapp):
    for _ in range(3):
        qapp.processEvents()


@pytest.fixture
def launches(qapp, tmp_path, dialogs):
    """Start the app several times on the same files (each call = one launch)."""
    from main import create_app_window
    windows = []

    def launch():
        state, window = create_app_window(tmp_path / "cpu_scheduler.db",
                                          tmp_path / "settings.json")
        window.resize(1300, 860)
        window.show()
        settle(qapp)
        windows.append(window)
        return state, window
    yield launch
    for window in windows:
        window.close()
        window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def start_tour(window, qapp, dialogs):
    window.start_tour()
    settle(qapp)
    return window.tour


def test_offered_once_per_launch_until_decided(launches, qapp, dialogs):
    state, window = launches()
    state.sign_up("Ayesha Khan", "ayesha@example.com", TEST_PASSWORD, TEST_PASSWORD)
    settle(qapp)
    assert dialogs["tour_asked"] == ["Ayesha"]  # "Not Now" by default in tests
    window.sign_out()
    state.sign_in("ayesha@example.com", TEST_PASSWORD)
    settle(qapp)
    assert dialogs["tour_asked"] == ["Ayesha"]  # not again during the same launch
    state2, _ = launches()
    state2.sign_in("ayesha@example.com", TEST_PASSWORD)
    settle(qapp)
    assert dialogs["tour_asked"] == ["Ayesha", "Ayesha"]  # asked again on the next launch


def test_dont_show_again_is_saved_per_account(launches, qapp, dialogs):
    dialogs["tour"] = "never"
    state, window = launches()
    state.sign_up("Ayesha Khan", "ayesha@example.com", TEST_PASSWORD, TEST_PASSWORD)
    settle(qapp)
    assert state.settings.tutorial == "never"
    state2, _ = launches()
    state2.sign_in("ayesha@example.com", TEST_PASSWORD)
    settle(qapp)
    assert dialogs["tour_asked"] == ["Ayesha"]  # never asked again
    state2.sign_out()
    state2.sign_up("Bilal Ahmed", "bilal@example.com", TEST_PASSWORD, TEST_PASSWORD)
    settle(qapp)
    assert dialogs["tour_asked"][-1] == "Bilal"  # someone else is still asked


def test_guests_are_asked_and_their_choice_is_saved(launches, qapp, dialogs, tmp_path):
    dialogs["tour"] = "never"
    state, window = launches()
    state.continue_as_guest()
    settle(qapp)
    assert dialogs["tour_asked"] == [None]
    assert '"tutorial": "never"' in (tmp_path / "settings.json").read_text()


def test_tour_walks_through_every_step(app_window, qapp, dialogs):
    state, window, _ = app_window
    tour = start_tour(window, qapp, dialogs)
    assert tour is not None and tour.isVisible() and tour.geometry() == window.rect()
    pages_seen = []
    for index, step in enumerate(tour.steps):
        settle(qapp)
        assert tour.index == index
        assert tour.counter.text() == f"Step {index + 1} of {len(tour.steps)}"
        assert window.current_page_key() == step.page
        spot = tour.target_rect()
        assert not spot.isEmpty(), f"step {index + 1}: highlighted widget not visible"
        assert window.rect().contains(tour.bubble.geometry()), f"step {index + 1}: bubble outside"
        pages_seen.append(step.page)
        tour.next()
    assert pages_seen[:4] == ["processes", "algorithms", "algorithms", "simulation"]
    assert "settings" in pages_seen and "history" in pages_seen
    settle(qapp)
    assert window.tour is None and state.settings.tutorial == "done"


def test_back_escape_and_keyboard(app_window, qapp, dialogs):
    state, window, _ = app_window
    tour = start_tour(window, qapp, dialogs)
    QCoreApplication.sendEvent(tour, QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.NoModifier))
    assert tour.index == 1 and tour.back_btn.isEnabled()
    QCoreApplication.sendEvent(tour, QKeyEvent(QEvent.KeyPress, Qt.Key_Left, Qt.NoModifier))
    assert tour.index == 0 and not tour.back_btn.isEnabled()
    QCoreApplication.sendEvent(tour, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    settle(qapp)
    assert window.tour is None and state.settings.tutorial == "done"


def test_do_it_for_me_actions(app_window, qapp, dialogs):
    state, window, _ = app_window
    tour = start_tour(window, qapp, dialogs)
    assert tour.action_btn.isVisibleTo(tour) and state.processes == []
    tour._run_action()  # step 1: load the sample
    assert len(state.processes) == 4 and "Loaded the sample" in tour.feedback.text()
    tour.next()
    tour.next()  # step 3: run
    tour._run_action()
    assert state.current_result is not None and "finished" in tour.feedback.text()
    tour.skip()


def test_tour_follows_resizing_and_theme_changes(app_window, qapp, dialogs):
    state, window, _ = app_window
    tour = start_tour(window, qapp, dialogs)
    tour.go(3)  # Gantt chart
    window.resize(980, 600)
    settle(qapp)
    assert tour.geometry() == window.rect()
    assert window.rect().contains(tour.bubble.geometry())
    state.set_theme("light")
    settle(qapp)
    assert tour.isVisible() and not tour.target_rect().isEmpty()
    tour.next()
    settle(qapp)
    assert window.rect().contains(tour.bubble.geometry())
    tour.skip()


def test_signing_out_closes_the_tour(app_window, qapp, dialogs):
    state, window, _ = app_window
    start_tour(window, qapp, dialogs)
    window.sign_out()
    settle(qapp)
    assert window.tour is None


def test_replay_from_settings_even_when_turned_off(app_window, qapp, dialogs):
    state, window, _ = app_window
    state.set_tutorial_preference("never")
    window.navigate("settings")
    assert "turned off" in window.pages["settings"].tour_note.text()
    window.start_tour()
    settle(qapp)
    assert window.tour is not None and window.tour.isVisible()
    window.tour.next()
    window.tour.skip()
    settle(qapp)
    assert state.settings.tutorial == "never"  # replaying does not change the choice
    window.pages["about"].help_btn.click()
    settle(qapp)
    assert window.tour is not None
    window.tour.skip()


def test_target_rect_is_inside_the_window(app_window, qapp, dialogs):
    state, window, _ = app_window
    tour = start_tour(window, qapp, dialogs)
    for index in range(len(tour.steps)):
        tour.go(index)
        settle(qapp)
        assert QRect(window.rect()).contains(tour.target_rect())
    tour.skip()


def test_tour_covers_mlfq_aging_fairness_and_the_quantum_sweep(app_window, qapp, dialogs):
    state, window, _ = app_window
    tour = start_tour(window, qapp, dialogs)
    titles = [step.title for step in tour.steps]
    assert len(tour.steps) == 13
    assert titles.index("Fairness and starvation") == titles.index("Analyse performance") + 1
    expected = {"Fairness and starvation": ("analysis", window.pages["analysis"].fair_card),
                "MLFQ, aging and starvation": ("algorithms",
                                               window.pages["algorithms"].adaptive_grid),
                "Choose the time quantum": ("algorithms", window.pages["algorithms"].sweep_card)}
    for title, (page, widget) in expected.items():
        index = titles.index(title)
        tour.go(index)
        settle(qapp)
        assert window.current_page_key() == page and tour.target is widget
        assert not tour.target_rect().isEmpty()
    texts = " ".join(step.text for step in tour.steps)
    for phrase in ("Multilevel Feedback Queue", "one queue per level", "aged", "⚠",
                   "Jain's fairness index", "Compare With / Without Aging", "knee"):
        assert phrase in texts
    tour.skip()


def test_run_the_sweep_for_me(app_window, qapp, dialogs):
    state, window, errors = app_window
    tour = start_tour(window, qapp, dialogs)
    tour.go([s.title for s in tour.steps].index("Choose the time quantum"))
    settle(qapp)
    assert tour.action_btn.text().endswith("Run the sweep for me")
    tour._run_action()  # no processes yet: explained in the bubble, no error dialog
    assert "Load processes first" in tour.feedback.text() and errors == []
    tour.go(0)
    tour._run_action()  # load the classic sample
    tour.go([s.title for s in tour.steps].index("Choose the time quantum"))
    tour._run_action()
    page = window.pages["algorithms"]
    assert page.sweep is not None and page.sweep_table.rowCount() == 8  # quanta 1..8
    assert f"q = {page.sweep.knee}" in tour.feedback.text()
    assert "80 % rule gives q = 8" in tour.feedback.text()  # all four bursts fit in 8
    tour.skip()


def test_every_step_fits_the_minimum_window(app_window, qapp, dialogs):
    state, window, _ = app_window
    window.resize(960, 560)
    settle(qapp)
    tour = start_tour(window, qapp, dialogs)
    for index in range(len(tour.steps)):
        tour.go(index)
        settle(qapp)
        assert window.rect().contains(tour.bubble.geometry()), tour.steps[index].title
        assert not tour.target_rect().isEmpty(), tour.steps[index].title
    tour.skip()


def test_each_highlighted_widget_is_scrolled_fully_into_view(app_window, qapp, dialogs):
    """A page shown for the first time may still grow below the target after the tour has
    scrolled; the tour scrolls again once the layout has settled, so the whole widget (not
    just its top) is visible. Jumping straight to a step reproduces a freshly shown page."""
    from PySide6.QtCore import QPoint
    state, window, _ = app_window
    tour = start_tour(window, qapp, dialogs)
    titles = [step.title for step in tour.steps]
    for title in ("MLFQ, aging and starvation", "Choose the time quantum",
                  "Fairness and starvation"):
        tour.go(titles.index(title))
        settle(qapp)
        target = tour.target
        whole = QRect(target.mapTo(window, QPoint(0, 0)), target.size())
        assert whole.height() < window.height() - 120  # small enough to fit on screen
        assert window.rect().contains(whole), f"{title}: highlighted widget cut off"
    tour.skip()
