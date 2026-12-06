"""Headless UI tests of the four Streamlit pages (streamlit.testing.AppTest)."""
from streamlit.testing.v1 import AppTest


def _btn(at, text):
    return next(b for b in at.button if text in b.label)


def test_full_user_journey(loaded):
    at = AppTest.from_file("../app.py", default_timeout=120)
    at.run()
    assert not at.exception
    assert any(m.label == "LLM disponibles" for m in at.metric)

    # Page 2: optimisation
    at.switch_page("pages/2_Workflow_Optimizer.py").run()
    assert not at.exception
    _btn(at, "Lancer l'optimisation").click().run()
    assert not at.exception
    assert any("Solution optimale" in s.value for s in at.success)
    assert any(m.label == "Tâches exécutées" and m.value == "10/10" for m in at.metric)

    # Page 2: infeasible budget is reported, not hidden
    at.number_input[0].set_value(1.0).run()
    _btn(at, "Lancer l'optimisation").click().run()
    assert any("irréalisable" in e.value for e in at.error)
    at.number_input[0].set_value(18.0).run()
    # settings survive a page switch
    at.switch_page("pages/1_Dashboard.py").run()
    at.switch_page("pages/2_Workflow_Optimizer.py").run()
    assert at.number_input[0].value == 18.0
    _btn(at, "Lancer l'optimisation").click().run()
    assert any("Solution optimale" in s.value for s in at.success)

    # Page 3: dynamic simulation
    at.switch_page("pages/3_Dynamic_Simulation.py").run()
    _btn(at, "Démarrer").click().run()
    assert not at.exception
    _btn(at, "Marquer comme terminées").click().run()
    assert not at.exception
    assert any(m.label == "Tâches terminées" and m.value == "3" for m in at.metric)
    _btn(at, "Ajouter et réoptimiser").click().run()
    assert not at.exception
    assert any(m.label == "Tâches restantes" and m.value == "8" for m in at.metric)
    _btn(at, "Appliquer et réoptimiser").click().run()
    assert not at.exception

    # Page 4: benchmark
    at.switch_page("pages/4_Benchmark_Sustainability.py").run()
    assert not at.exception
    assert any("Réduction énergie" in m.label for m in at.metric)
