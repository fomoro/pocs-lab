import os
import csv
from math import ceil
from playwright.sync_api import sync_playwright

# CONFIGURACIÓN
BASE = "https://co.computrabajo.com"
QUERY = "?pubdate=1"  # 1 = hoy, puedes cambiarlo según necesites
FOLDER_NAME = "ofertas_scraped"
EMPLEOS = ["azure", "software", "arquitecto", "sql", "scrum", "python"]

def run():
    os.makedirs(FOLDER_NAME, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        for term in EMPLEOS:
            print(f"\n>>> Buscando: {term}")
            url_completa = f"{BASE}/trabajo-de-{term}{QUERY}"
            page.goto(url_completa, wait_until="domcontentloaded")

            if page.locator("a.cc-btn.cc-dismiss").is_visible():
                page.locator("a.cc-btn.cc-dismiss").click()

            # Calcular el total de páginas
            try:
                total_resultados_texto = page.locator("h1.title_page span.fwB").first.inner_text().strip().replace(".", "")
                total_resultados = int(total_resultados_texto)
                total_paginas = ceil(total_resultados / 20)
                print(f"Total de resultados para {term}: {total_resultados} en {total_paginas} páginas.")
            except:
                print(f"Sin resultados para '{term}'.")
                continue

            data = []

            # Bucle de paginación
            for pagina in range(1, total_paginas + 1):
                if pagina > 1:
                    nueva_url = f"{url_completa}&p={pagina}"
                    print(f"Procesando página {pagina} de {term}...")
                    page.goto(nueva_url, wait_until="domcontentloaded")
                else:
                    print(f"Procesando página 1 de {term}...")

                ofertas = page.locator("article.box_offer")
                total_ofertas_pagina = ofertas.count()

                for i in range(total_ofertas_pagina):
                    item = ofertas.nth(i)

                    job_id = item.get_attribute("data-id")
                    titulo = item.locator("h2 a.js-o-link").inner_text().strip()

                    href = item.locator("h2 a.js-o-link").get_attribute("href")
                    url = BASE + href.split("#")[0] if href else "N/A"

                    empresa_locator = item.locator("a[offer-grid-article-company-url]")
                    empresa = empresa_locator.first.inner_text().strip() if empresa_locator.count() > 0 else "N/A"

                    ciudad_locator = item.locator("p.fs16.fc_base.mt5 span.mr10")
                    ciudad = ciudad_locator.last.inner_text().strip() if ciudad_locator.count() > 0 else "N/A"

                    fecha_locator = item.locator("p.fs13.fc_aux.mt15")
                    fecha = fecha_locator.first.inner_text().strip() if fecha_locator.count() > 0 else "N/A"

                    data.append([job_id, titulo, empresa, ciudad, fecha, url])

            # Guardar CSV para este empleo específico
            if data:
                path = os.path.join(FOLDER_NAME, f"ofertas_{term}.csv")
                with open(path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["id", "titulo", "empresa", "ciudad", "fecha", "url"])
                    writer.writerows(data)
                print(f"✅ Archivo guardado: {path} con {len(data)} ofertas de {term}.")

        print("\nProceso terminado. Presiona ENTER para cerrar el navegador...")
        input()
        browser.close()

if __name__ == "__main__":
    run()
