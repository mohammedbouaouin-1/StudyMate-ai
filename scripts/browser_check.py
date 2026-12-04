"""Vérification visuelle de démonstration dans un vrai navigateur (CI)."""
from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> None:
    output = Path("browser-screenshots")
    output.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto("http://127.0.0.1:8501", wait_until="domcontentloaded")
        page.get_by_role("heading", name="Bonjour, prêt à réviser ?").wait_for(timeout=60000)
        page.screenshot(path=str(output / "01-accueil-vide.png"), full_page=True)
        page.get_by_role("button", name="Mes cours", exact=True).click()
        page.get_by_role("button", name="Charger le cours d'exemple", exact=True).click()
        page.get_by_text("Bibliothèque", exact=True).first.wait_for()
        page.get_by_text("Document «", exact=False).first.wait_for(timeout=30000)
        page.screenshot(path=str(output / "02-bibliotheque.png"), full_page=True)
        page.get_by_role("button", name="Accueil", exact=True).click()
        page.get_by_role("heading", name="Accès rapide").wait_for()
        page.screenshot(path=str(output / "03-dashboard.png"), full_page=True)

        for label, heading in [
            ("Tuteur IA", "Tuteur de cours"),
            ("Générer un quiz", "Créer un quiz sur mesure"),
            ("Planning", "Mon planning de révision"),
            ("Paramètres", "Paramètres et confidentialité"),
        ]:
            page.get_by_role("button", name=label, exact=True).first.click()
            page.get_by_role("heading", name=heading, exact=True).wait_for(timeout=30000)
            assert page.get_by_test_id("stException").count() == 0
            page.screenshot(path=str(output / f"{label.lower().replace(' ', '-')}.png"), full_page=True)

        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                  device_scale_factor=1, has_touch=True)
        mobile.goto("http://127.0.0.1:8501", wait_until="domcontentloaded")
        mobile.get_by_role("heading", name="Bonjour, prêt à réviser ?").wait_for(timeout=60000)
        assert mobile.get_by_test_id("stException").count() == 0
        mobile.screenshot(path=str(output / "04-mobile.png"), full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
