"""Contrôle des douze pages dans Chromium et captures de démonstration."""
from pathlib import Path
import re

from playwright.sync_api import Page, expect, sync_playwright


OUTPUT = Path("browser-screenshots")
URL = "http://127.0.0.1:8501"

PAGES = [
    ("Accueil", "À mon bureau"),
    ("Mes cours", "Mes cours, mes repères"),
    ("Tuteur IA", "Une question au cours"),
    ("Générer un quiz", "Fermer le cours, ouvrir le quiz"),
    ("Passer un quiz", "À vous de jouer"),
    ("Fiches de révision", "Les fiches à retourner"),
    ("Carnet d’erreurs", "Ce que mes erreurs m’apprennent"),
    ("Rendez-vous", "Mon rendez-vous avec le cours"),
    ("Planning", "Les prochains rendez-vous"),
    ("Fil des connaissances", "Le fil des connaissances"),
    ("Suivi & ML", "Ce que je retiens"),
    ("Paramètres", "Les coulisses du carnet"),
]


def open_page(page: Page, label: str, heading: str) -> None:
    page.get_by_test_id("stSidebar").get_by_role("button", name=label, exact=True).click()
    expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible(timeout=60000)
    expect(page.get_by_test_id("stApp")).to_have_attribute("data-test-script-state", "notRunning", timeout=60000)
    expect(page.get_by_test_id("stException")).to_have_count(0)


def capture(page: Page, filename: str) -> None:
    # Le titre est rendu avant le reste de la page : attendre la fin du rerun.
    expect(page.get_by_test_id("stApp")).to_have_attribute(
        "data-test-script-state", "notRunning", timeout=60000,
    )
    expect(page.get_by_test_id("stException")).to_have_count(0)
    page.evaluate("document.fonts.ready")
    # Vérifier que la nouvelle feuille de style est réellement appliquée.
    expect(page.locator(".sm-title")).to_have_css("font-family", re.compile("DM Serif Display"))
    expect(page.locator(".stApp")).to_have_css("background-color", "rgb(255, 249, 239)")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2"), "Débordement horizontal"
    page.screenshot(path=str(OUTPUT / filename), full_page=True, animations="disabled")


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        try:
            page.goto(URL, wait_until="domcontentloaded")
            expect(page.get_by_role("heading", name="À mon bureau")).to_be_visible(timeout=60000)
            capture(page, "00-accueil-vide.png")
            open_page(page, "Mes cours", "Mes cours, mes repères")
            page.get_by_role("button", name="Charger le cours d'exemple", exact=True).click()
            expect(page.get_by_text("Document «", exact=False).first).to_be_visible(timeout=60000)
            open_page(page, "Générer un quiz", "Fermer le cours, ouvrir le quiz")
            page.get_by_role("button", name="Générer le quiz", exact=True).click()
            expect(page.get_by_role("button", name="Passer ce quiz maintenant")).to_be_visible(timeout=60000)

            for index, (label, heading) in enumerate(PAGES, 1):
                open_page(page, label, heading)
                capture(page, f"{index:02d}-ordinateur.png")
                print(f"Page vérifiée : {label}")

            mobile = browser.new_page(viewport={"width": 390, "height": 844},
                                      device_scale_factor=1, has_touch=True)
            mobile.goto(URL, wait_until="domcontentloaded")
            expect(mobile.get_by_role("heading", name="À mon bureau")).to_be_visible(timeout=60000)
            capture(mobile, "13-mobile-accueil.png")
        except Exception:
            capture_on_error = OUTPUT / "erreur-ordinateur.png"
            page.screenshot(path=str(capture_on_error), full_page=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main()
