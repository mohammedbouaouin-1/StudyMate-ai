"""Contrôle des douze pages dans Chromium et captures de démonstration."""
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright


OUTPUT = Path("browser-screenshots")
URL = "http://127.0.0.1:8501"

PAGES = [
    ("Accueil", "Accueil"),
    ("Mes cours", "Mes cours"),
    ("Apprendre", "Tuteur IA"),
    ("Apprendre", "Fil des connaissances"),
    ("S’entraîner", "Générer un quiz"),
    ("S’entraîner", "Passer un quiz"),
    ("S’entraîner", "Examen blanc"),
    ("S’entraîner", "Réponse libre"),
    ("Réviser", "Rendez-vous"),
    ("Réviser", "Fiches de révision"),
    ("Réviser", "Carnet d’erreurs"),
    ("Réviser", "Planning"),
    ("Ma progression", "Suivi & ML"),
    ("Ma progression", "Bilan hebdomadaire"),
    ("Paramètres", "Paramètres"),
]


def open_page(page: Page, group: str, heading: str) -> None:
    sidebar = page.get_by_test_id("stSidebar")
    sidebar.get_by_role("button", name=group, exact=True).click()
    expect(page.get_by_test_id("stApp")).to_have_attribute("data-test-script-state", "notRunning", timeout=60000)
    if group != heading:
        page.get_by_test_id("stMain").get_by_role("button", name=heading, exact=True).click()
    expect(page.get_by_test_id("stMain").get_by_role("heading", name=heading, exact=True)).to_be_visible(timeout=60000)
    expect(page.get_by_test_id("stApp")).to_have_attribute("data-test-script-state", "notRunning", timeout=60000)
    expect(page.get_by_test_id("stException")).to_have_count(0)


def capture(page: Page, filename: str) -> None:
    # Le titre est rendu avant le reste de la page : attendre la fin du rerun.
    expect(page.get_by_test_id("stApp")).to_have_attribute(
        "data-test-script-state", "notRunning", timeout=60000,
    )
    expect(page.get_by_test_id("stException")).to_have_count(0)
    page.evaluate("document.fonts.ready")
    # Vérifier que l’interface ne contient plus les anciens composants HTML.
    expect(page.locator(".sm-title, .sm-card, .sm-notebook")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2"), "Débordement horizontal"
    page.screenshot(path=str(OUTPUT / filename), full_page=True, animations="disabled")


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        try:
            page.goto(URL, wait_until="domcontentloaded")
            expect(page.get_by_role("heading", name="Accueil")).to_be_visible(timeout=60000)
            capture(page, "00-accueil-vide.png")
            open_page(page, "Mes cours", "Mes cours")
            page.get_by_role("button", name="Charger le cours d'exemple", exact=True).click()
            expect(page.get_by_text("Document «", exact=False).first).to_be_visible(timeout=60000)
            open_page(page, "S’entraîner", "Générer un quiz")
            page.get_by_role("button", name="Générer le quiz", exact=True).click()
            expect(page.get_by_role("button", name="Passer ce quiz maintenant")).to_be_visible(timeout=60000)

            for index, (group, heading) in enumerate(PAGES, 1):
                open_page(page, group, heading)
                capture(page, f"{index:02d}-ordinateur.png")
                print(f"Page vérifiée : {heading}")

            mobile = browser.new_page(viewport={"width": 390, "height": 844},
                                      device_scale_factor=1, has_touch=True)
            mobile.goto(URL, wait_until="domcontentloaded")
            expect(mobile.get_by_role("heading", name="Accueil")).to_be_visible(timeout=60000)
            capture(mobile, "16-mobile-accueil.png")
        except Exception:
            capture_on_error = OUTPUT / "erreur-ordinateur.png"
            page.screenshot(path=str(capture_on_error), full_page=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main()
