import os
from math import ceil
import csv
from datetime import datetime
from playwright.sync_api import sync_playwright

# 1. CONFIGURACIÓN
BASE = "https://www.elempleo.com"
#QUERY = "PublishDate=hace-1-semana"
QUERY = "PublishDate=hoy"
FOLDER_NAME = "ofertas_scraped"
EMPLEOS = [
    "azure", "software", "sql", "scrum", "python", "togaf",
    "arquitecto de soluciones", "arquitecto empresarial", "full-stack", "fullstack"
]

# Tus etiquetas de interés (se compararán en minúsculas y por coincidencia parcial)
TAGS_INTERES =  [
  "azure", "devops", "arquitecto de soluciones", "arquitecto de software", ".net", "sql", "sql server", "scrum", "aws", "python", "full-stack",
  "fullstack", "graphQL", "angular", "wcf", "java", "data mesh", "data factory", "ssis", "llm", "etl", "togaf", "mcp", "docker", "cosmos db",
  "microservices", "software architecture", "solution architecture", "enterprise architecture", "cloud architecture", "azure architecture", "aks",
  "cloud migration", "kubernetes", "azure devops", "event-driven", "clean architecture", "api design", "software governance", "redis", "postgresql",
  "ingeniero de sistemas", "desarrollador de software", "data warehouse", "inteligencia artificial", "desarrollador" , "software"
]

def build_url(term, page_number):
    search_path = f"/co/ofertas-empleo/trabajo-{term}"
    if page_number == 1:
        return f"{BASE}{search_path}?{QUERY}"
    else:
        return f"{BASE}{search_path}/{page_number}?{QUERY}"

def run():
    os.makedirs(FOLDER_NAME, exist_ok=True)
    # Normalizamos tus tags a minúsculas una sola vez para ahorrar proceso
    tags_interes_lower = [t.lower().strip() for t in TAGS_INTERES]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        cookies_aceptadas = False

        for term in EMPLEOS:
            print(f"\n>>> Buscando: {term}")
            initial_url = build_url(term, 1)
            page.goto(initial_url, wait_until="domcontentloaded")

            if not cookies_aceptadas:
                banner = page.locator('button.btnAcceptPolicyNavigationCO')
                if banner.is_visible():
                    banner.click()
                cookies_aceptadas = True

            try:
                total_results_text = page.locator("strong.js-total-results").first.inner_text().strip().replace(".", "")
                total_results = int(total_results_text)

                results_per_page = int(page.locator("select#ResultsByPage option[selected]").first.get_attribute("value"))
                total_pages = ceil(total_results / results_per_page)
            except:
                print(f"Sin resultados para '{term}'")
                continue

            oportunidades_clave = []
            descarte_tecnico = []

            for page_number in range(1, total_pages + 1):
                if page_number > 1:
                    page.goto(build_url(term, page_number), wait_until="domcontentloaded")

                print(f"Procesando página {page_number} de {term}...")
                ofertas = page.locator("div.result-item")

                for i in range(ofertas.count()):
                    item = ofertas.nth(i)
                    data_url = item.locator("div.area-bind").first.get_attribute("data-url")
                    if not data_url: continue

                    job_id = data_url.split("-")[-1]
                    titulo = item.locator("h2.item-title a.js-offer-title").inner_text().strip()
                    full_url = BASE + data_url

                    try:
                        empresa = item.locator(".js-offer-company").inner_text().strip()
                    except: empresa = "N/A"

                    try:
                        ciudad = item.locator(".js-offer-city").inner_text().strip()
                    except: ciudad = "N/A"

                    # Extraer y normalizar tags de la página
                    tags_pagina = []
                    try:
                        tag_elements = item.locator(".content-tags span").all_inner_texts()
                        tags_pagina = [t.strip().lower() for t in tag_elements if t.strip()]
                    except: pass

                    tags_str = " - ".join(tags_pagina)
                    fila = [job_id, term, titulo, empresa, ciudad, tags_str, full_url]

                    # LÓGICA DE FILTRADO MEJORADA (Búsqueda parcial)
                    es_interesante = False
                    for t_interes in tags_interes_lower:
                        # Verifica si nuestro tag de interés está contenido en alguno de los tags de la página
                        if any(t_interes in t_pag for t_pag in tags_pagina):
                            es_interesante = True
                            break

                    if es_interesante:
                        oportunidades_clave.append(fila)
                    else:
                        descarte_tecnico.append(fila)

            # EXPORTAR
            fecha_hoy = datetime.now().strftime("%Y%m%d")
            headers = ["id", "empleo_buscado", "titulo", "empresa", "ciudad", "tags", "url"]

            if oportunidades_clave:
                path = os.path.join(FOLDER_NAME, f"{fecha_hoy}_{term}_oportunidades_clave.csv")
                with open(path, mode="w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(oportunidades_clave)
                print(f"-> {len(oportunidades_clave)} OPORTUNIDADES CLAVE guardadas.")

            if descarte_tecnico:
                path = os.path.join(FOLDER_NAME, f"{fecha_hoy}_{term}_descarte_tecnico.csv")
                with open(path, mode="w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(descarte_tecnico)
                print(f"-> {len(descarte_tecnico)} ofertas enviadas a DESCARTE TÉCNICO.")

        browser.close()

if __name__ == "__main__":
    run()
