import argparse
import base64
import hashlib
import json
import re
import sys
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import unquote_to_bytes, urldefrag, urlparse
from typing import Dict, List, Set, Any
from playwright.sync_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeoutError, sync_playwright

CONTROLS = "a[href], button[aria-controls], [role=tab][aria-controls], details > summary:first-of-type"
IMAGE_EXTENSIONS = {
    "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
    "image/gif": ".gif", "image/svg+xml": ".svg", "image/avif": ".avif",
    "image/bmp": ".bmp", "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico",
}
IMAGE_STATE = r"""element => {
    const images = new Set();
    for (const node of [element, ...element.querySelectorAll("*")]) {
        if (!node.checkVisibility({visibilityProperty: true, opacityProperty: true})) continue;
        if (node instanceof HTMLImageElement) {
            const source = node.currentSrc || node.src;
            if (source) images.add(source);
        }
        for (const match of getComputedStyle(node).backgroundImage.matchAll(/url\(["']?(.*?)["']?\)/g)) {
            images.add(new URL(match[1], node.baseURI).href);
        }
    }
    return [...images];
}"""

PREPARE_IMAGES = """async element => {
    for (const image of element.querySelectorAll('img[loading="lazy"]')) {
        if (image.checkVisibility({visibilityProperty: true})) image.loading = "eager";
    }
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
}"""
SECTION_STATE = """element => {
    const visible = node => node.checkVisibility({visibilityProperty: true});
    if (!visible(element) || (element.matches("details") && !element.open)) return null;
    const text = element.innerText.trim();
    const fields = [...element.querySelectorAll("input, select, textarea")]
        .filter(node => visible(node) && !["hidden", "submit", "button", "reset", "image"].includes(node.type))
        .map(node => ({
            etiqueta: [...(node.labels ?? [])].map(label => label.innerText.trim()).filter(Boolean).join(" ")
                || node.getAttribute("aria-label") || node.placeholder || node.name,
            tipo: node.type,
            obligatorio: node.required || node.getAttribute("aria-required") === "true"
        }));
    const images = (""" + IMAGE_STATE + """)(element);
    return text || fields.length || images.length ? {text, fields, images} : null;
}"""


def download_images(context, sources, referer, site_folder, folder):
    """Devuelve rutas relativas y errores de las imágenes visibles en un contenedor."""
    files = []
    errors = []
    for source in dict.fromkeys(sources):
        try:
            if source.startswith("data:image/"):
                header, encoded = source.split(",", 1)
                content_type = header[5:].split(";", 1)[0].lower()
                payload = unquote_to_bytes(encoded)
                if header.lower().endswith(";base64"):
                    payload = base64.b64decode(payload, validate=True)
            elif urlparse(source).scheme in {"http", "https"}:
                response = context.request.get(
                    urldefrag(source).url, headers={"Referer": urldefrag(referer).url}, timeout=10000,
                )
                try:
                    if not response.ok:
                        raise ValueError(f"HTTP {response.status}")
                    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    payload = response.body()
                finally:
                    response.dispose()
            else:
                raise ValueError("Origen de imagen no compatible")
            extension = IMAGE_EXTENSIONS.get(content_type)
            if not extension or not payload:
                raise ValueError(f"Respuesta vacía o formato no compatible: {content_type}")
            digest = hashlib.sha256(payload).hexdigest()[:16]
            relative = folder / f"{digest}{extension}"
            destination = site_folder / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.exists():
                with TemporaryDirectory(dir=destination.parent) as directory:
                    pending = Path(directory) / destination.name
                    pending.write_bytes(payload)
                    pending.replace(destination)
            if relative.as_posix() not in files:
                files.append(relative.as_posix())
        except (PlaywrightError, OSError, ValueError) as error:
            label = "imagen embebida" if source.startswith("data:") else source
            errors.append({"origen": label, "error": str(error).splitlines()[0]})
    return {"archivos": files, "errores": errors}


def append_image_links(lines, files):
    if files:
        lines.extend(["", "IMÁGENES:"])
        lines.extend(f"• {file}" for file in files)

class SiteManager:
    """Descubre rutas y exporta páginas y secciones interactivas."""

    def __init__(self, json_path: Path | str, base_output_dir: Path | str) -> None:
        self.json_path = Path(json_path)
        self.base_output_dir = Path(base_output_dir)

    def load_sites(self) -> List[Dict[str, Any]]:
        with open(self.json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        raw_items = data.get("urls") if "urls" in data else data.get("sitios", [])
        sites: List[Dict[str, Any]] = []
        for item in raw_items:
            url = item if isinstance(item, str) else item["url"]
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError(f"URL HTTP(S) inválida: {url}")

            if isinstance(item, str) or "nombre" not in item:
                host = parsed.hostname.removeprefix("www.")
                base_host = host.rsplit(".", 1)[0] if "." in host else host
                nombre = re.sub(r"[^a-z0-9_-]", "-", base_host.lower()).strip("-")
            else:
                nombre = item["nombre"]
                if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", nombre):
                    raise ValueError("El nombre del sitio debe usar letras minúsculas, números, guiones o guiones bajos.")

            sites.append({"nombre": nombre, "url": url})
        return sites

    def sanitize_slug(self, url: str) -> str:
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        if not path:
            return "index"
        clean = re.sub(r"[^\w\-_]", "_", path.replace("/", "_").lower())
        return re.sub(r"_+", "_", clean).strip("_")

    # =========================================================================
    # TAREA 2: Obtener rutas activas y guardar rutas_activas.json
    # =========================================================================
    def fetch_sitemap_urls(self, base_url: str) -> Set[str]:
        urls: Set[str] = set()
        parsed_base = urlparse(base_url)
        candidates = [
            f"{parsed_base.scheme}://{parsed_base.netloc}/sitemap.xml",
            f"{parsed_base.scheme}://{parsed_base.netloc}/sitemap_index.xml",
            f"{parsed_base.scheme}://{parsed_base.netloc}/page-sitemap.xml",
        ]

        for sitemap_url in candidates:
            try:
                req = urllib.request.Request(sitemap_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    if resp.status == 200:
                        root = ET.fromstring(resp.read())
                        for elem in root.iter():
                            if elem.tag.endswith("loc") and elem.text:
                                loc_url = elem.text.strip().rstrip("/")
                                parsed_loc = urlparse(loc_url)
                                if parsed_loc.scheme in {"http", "https"} and parsed_loc.netloc == parsed_base.netloc and not parsed_loc.path.lower().endswith((".png", ".jpg", ".pdf", ".xml")):
                                    urls.add(loc_url)
            except Exception:
                continue
        return urls

    def generate_rutas_activas_json(self, browser, site_info: Dict[str, Any]) -> Path:
        """MÉTODO TAREA 2: Rastra todas las rutas del sitio y genera rutas_activas.json"""
        site_name = site_info.get("nombre", "sitio")
        base_url = site_info.get("url", "").strip()

        site_folder = self.base_output_dir / site_name
        site_folder.mkdir(parents=True, exist_ok=True)

        found_urls: Set[str] = {base_url.rstrip("/")}
        found_urls.update(self.fetch_sitemap_urls(base_url))

        context = browser.new_context()
        page = context.new_page()

        try:
            page.goto(base_url, wait_until="domcontentloaded", timeout=25000)
            domain = urlparse(base_url).netloc.lower()
            hrefs = page.locator("a[href]").evaluate_all("elements => elements.map(e => e.href)")
            for href in hrefs:
                if not href or any(href.startswith(p) for p in ["javascript:", "mailto:", "tel:"]):
                    continue
                p_href = urlparse(href)
                if p_href.scheme in {"http", "https"} and p_href.netloc.lower() == domain:
                    clean_url = f"{p_href.scheme}://{domain}{p_href.path.rstrip('/')}"
                    if not any(clean_url.endswith(ext) for ext in [".png", ".jpg", ".pdf", ".css", ".js"]):
                        found_urls.add(clean_url)
        except Exception:
            pass

        detailed_routes: List[Dict[str, Any]] = []
        for url in sorted(list(found_urls)):
            title = "Desconocido"
            status_code = 200
            activa = True
            try:
                res = page.goto(url, wait_until="domcontentloaded", timeout=15000)
                if res:
                    status_code = res.status
                title = page.title().strip()
                if status_code >= 400 or title == "":
                    activa = False
            except Exception:
                status_code = 500
                activa = False

            detailed_routes.append({
                "url": url,
                "archivo": f"{self.sanitize_slug(url)}.txt" if activa else None,
                "titulo": title,
                "estado_http": status_code,
                "activa": activa
            })

        context.close()

        json_path = site_folder / "_rutas_activas.json"
        self.write_manifest(json_path, {
            "sitio": site_name,
            "extraccion_completa": False,
            "base_url": base_url,
            "total_rutas_activas": sum(route["activa"] for route in detailed_routes),
            "rutas": detailed_routes,
        })

        return json_path

    def write_manifest(self, path, data):
        with TemporaryDirectory(dir=path.parent) as directory:
            pending = Path(directory) / path.name
            pending.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            pending.replace(path)

    # =========================================================================
    # TAREA 3: Exportar el texto de la página y sus secciones
    # =========================================================================
    def create_contenido_txt(self, page, site_name: str, route_info: Dict[str, Any]) -> Path:
        """Guarda el texto principal y registra el resultado de las interacciones."""
        url = route_info["url"]
        slug = self.sanitize_slug(url)

        # 1. Asegurar carpeta del sitio
        site_folder = self.base_output_dir / site_name
        site_folder.mkdir(parents=True, exist_ok=True)

        title = route_info.get("titulo", "Sin Título")
        status_code = route_info.get("estado_http", 200)
        meta_desc = ""
        headings_h1 = []
        headings_h2 = []
        paragraphs = []
        sections = []

        res = page.goto(url, wait_until="domcontentloaded", timeout=20000)
        if res:
            status_code = res.status
            if status_code >= 400:
                raise PlaywrightError(f"HTTP {status_code} al extraer {url}")
        title = page.title().strip()

        meta_el = page.locator('meta[name="description"]')
        if meta_el.count() > 0:
            meta_desc = (meta_el.first.get_attribute("content") or "").strip()

        headings_h1 = [h.strip() for h in page.locator("h1").all_inner_texts() if h.strip()]
        headings_h2 = [h.strip() for h in page.locator("h2").all_inner_texts() if h.strip()]

        raw_p = page.locator("body").inner_text().splitlines()
        for p_text in raw_p:
            clean_p = re.sub(r"\s+", " ", p_text).strip()
            if clean_p and clean_p not in paragraphs:
                paragraphs.append(clean_p)
        sections = self.discover_sections(page)
        body = page.locator("body")
        body.evaluate(PREPARE_IMAGES)
        images = download_images(
            page.context, body.evaluate(IMAGE_STATE), page.url, site_folder, Path(slug),
        )

        references = {}
        section_images = {}
        started = perf_counter()
        failures = []
        captured = 0
        for section in sections:
            try:
                result = self.extract_section(page.context, url, site_folder, slug, section)
            except PlaywrightError as error:
                failures.append({"control": section["labels"], "error": str(error).splitlines()[0]})
                continue
            if result:
                captured += 1
                labels, file, assets = result
                section_images[file] = assets
                for label in labels:
                    references.setdefault(label, []).append(file)

        # 2. Armar contenido de texto
        lines = [
            "=" * 80,
            f"SITIO: {site_name}",
            f"RUTA: {url}",
            f"ESTADO HTTP: {status_code}",
            "=" * 80,
            f"TÍTULO: {title}",
            "",
        ]

        if meta_desc:
            lines.append(f"DESCRIPCIÓN: {meta_desc}\n")

        if headings_h1:
            lines.append("ENCABEZADOS H1:")
            for h in headings_h1:
                lines.append(f"  - {h}")
            lines.append("")

        if headings_h2:
            lines.append("ENCABEZADOS H2:")
            for h in headings_h2[:15]:
                lines.append(f"  - {h}")
            lines.append("")

        lines.append("TEXTO VISIBLE:")
        lines.append("-" * 40)
        pending = dict(references)
        for p in paragraphs:
            files = pending.pop(p, [])
            reference = f" → {', '.join(files)}" if files else ""
            lines.append(f"• {p}{reference}\n")

        if pending:
            lines.append("SECCIONES VINCULADAS:")
            for label, files in pending.items():
                lines.extend(f"• {label} → {file}" for file in files)

        append_image_links(lines, images["archivos"])
        # 3. Escribir el archivo <slug>.txt
        txt_path = site_folder / f"{slug}.txt"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        route_info["interacciones"] = {
            "detectadas": len(sections),
            "capturadas": captured,
            "segundos": round(perf_counter() - started, 2),
            "errores": failures,
        }
        route_info["imagenes"] = images
        route_info["imagenes_secciones"] = section_images
        route_info["extraccion_completa"] = (
            not failures and not images["errores"]
            and not any(assets["errores"] for assets in section_images.values())
        )
        return txt_path

    def discover_sections(self, page):
        """Identifica relaciones entre controles y secciones en el DOM."""
        return page.locator(CONTROLS).evaluate_all("""controls => {
            const sections = [];
            const seen = new Map();
            for (const [index, control] of controls.entries()) {
                if (!control.checkVisibility({visibilityProperty: true})) continue;
                const bounds = control.getBoundingClientRect();
                if (bounds.width <= 1 || bounds.height <= 1) continue;
                if (control.form && control.type !== "button") continue;
                const label = control.innerText.trim() || control.getAttribute("aria-label");
                if (!label) continue;
                let id = control.getAttribute("aria-controls");
                let parent = null;
                if (control.matches("a[href]")) {
                    const link = new URL(control.href, location.href);
                    const hash = link.hash;
                    link.hash = "";
                    if (!hash || link.href !== location.href.split("#")[0]
                        || control.hasAttribute("download") || (control.target && control.target !== "_self")) continue;
                    try { id ||= decodeURIComponent(hash.slice(1)); }
                    catch { continue; }
                } else if (control.matches("summary")) {
                    parent = control.parentElement;
                    if (parent.open) continue;
                    id = parent.id;
                }
                if (!id && !parent) continue;
                const target = parent || document.getElementById(id);
                if (!target) continue;
                if (seen.has(target)) {
                    const labels = seen.get(target).labels;
                    if (!labels.includes(label)) labels.push(label);
                    continue;
                }
                const section = {index, id: id || `seccion-${index + 1}`, labels: [label],
                    selector: parent ? null : "#" + CSS.escape(id)};
                sections.push(section);
                seen.set(target, section);
            }
            return sections;
        }""")

    def extract_section(self, context, url, site_folder, slug, section):
        """Exporta una sección cuando el control revela contenido."""
        page = context.new_page()
        section_id = re.sub(r"[^a-z0-9_-]+", "-", section["id"].lower()).strip("-")
        relative = Path(f"{slug}_secciones") / f"{section_id or 'seccion'}.txt"
        try:
            source_url = None
            # Restringe las solicitudes durante la lectura de una sección.
            def filter_request(route):
                request = route.request
                if request.method not in {"GET", "HEAD"} or (
                    source_url and request.is_navigation_request()
                ):
                    route.abort()
                else:
                    route.continue_()

            page.route("**/*", filter_request)
            page.add_init_script("""document.addEventListener("submit", event => {
                event.preventDefault();
                event.stopImmediatePropagation();
            }, true);""")
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
            source_url = urldefrag(page.url).url
            if section not in self.discover_sections(page):
                raise PlaywrightError(f"El control de {section['id']} cambió al volver a cargar la página.")
            trigger = page.locator(CONTROLS).nth(section["index"])
            target = page.locator(section["selector"]).first if section["selector"] else trigger.locator("..")
            before = target.evaluate(SECTION_STATE)
            trigger.click(timeout=2500)
            try:
                page.wait_for_function(
                    f"""([element, before]) => {{
                        const after = ({SECTION_STATE})(element);
                        return after && JSON.stringify(before) !== JSON.stringify(after) ? after : false;
                    }}""",
                    arg=[target.element_handle(), before],
                    timeout=2500,
                )
            except PlaywrightTimeoutError:
                return None
            state = target.evaluate(f"""async element => {{
                const animations = element.getAnimations({{subtree: true}}).filter(
                    animation => animation.playState === "running" &&
                        Number.isFinite(animation.effect.getComputedTiming().endTime));
                await Promise.race([
                    Promise.allSettled(animations.map(animation => animation.finished)),
                    new Promise(resolve => setTimeout(resolve, 1200))
                ]);
                return ({SECTION_STATE})(element);
            }}""")
            if not state or state == before:
                return None
            target.evaluate(PREPARE_IMAGES)
            images = download_images(
                context, target.evaluate(IMAGE_STATE), page.url, site_folder, relative.with_suffix(""),
            )
        finally:
            page.close()

        path = site_folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"PÁGINA: {url}", f"CONTROL: {', '.join(section['labels'])}", "", state["text"]]
        fields = state["fields"]
        if fields:
            lines.extend(["", "CAMPOS DEL FORMULARIO:"])
            for field in fields:
                requirement = "obligatorio" if field["obligatorio"] else "opcional"
                lines.append(f"• {field['etiqueta']} ({field['tipo']}, {requirement})")
        append_image_links(lines, images["archivos"])
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return section["labels"], relative.as_posix(), images


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    base_dir = Path(__file__).parent
    parser = argparse.ArgumentParser(description="Extrae texto e imágenes visibles de sitios web.")
    parser.add_argument("--config", type=Path, default=base_dir / "urls.json")
    parser.add_argument("--salida", type=Path, default=base_dir / "output")
    parser.add_argument("--sitio", help="Procesa solo el sitio con este nombre.")
    parser.add_argument("--actualizar", action="store_true", help="Vuelve a extraer aunque exista una salida anterior.")
    args = parser.parse_args()

    manager = SiteManager(json_path=args.config, base_output_dir=args.salida)
    sites = manager.load_sites()
    if args.sitio:
        sites = [site for site in sites if site["nombre"] == args.sitio]
        if not sites:
            parser.error(f"Sitio no encontrado: {args.sitio}")
    all_sites_active = bool(sites)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        for site in sites:
            site_name = site["nombre"]
            rutas_json_file = args.salida / site_name / "_rutas_activas.json"

            if rutas_json_file.exists() and not args.actualizar:
                with open(rutas_json_file, "r", encoding="utf-8") as f:
                    existing_data = json.load(f)
                if (existing_data.get("extraccion_completa")
                    and existing_data.get("base_url") == site["url"].strip()
                    and all("imagenes" in route for route in existing_data["rutas"] if route["activa"])):
                    print(f"{site_name}: ya existe ({existing_data['total_rutas_activas']} rutas), se omite.")
                    continue

            # Tarea 2: Generar _rutas_activas.json
            rutas_json_file = manager.generate_rutas_activas_json(browser, site)

            # Tarea 3: Leer rutas_activas.json y generar contenido.txt por cada ruta
            with open(rutas_json_file, "r", encoding="utf-8") as f:
                rutas_data = json.load(f)
            active_routes = [route for route in rutas_data["rutas"] if route["activa"]]
            context = browser.new_context(service_workers="block")
            try:
                page = context.new_page()
                for route_info in active_routes:
                    try:
                        manager.create_contenido_txt(page, site_name, route_info)
                    except (PlaywrightError, OSError) as error:
                        route_info["error_extraccion"] = str(error).splitlines()[0]
                        print(f"{route_info['url']}: {route_info['error_extraccion']}", file=sys.stderr)
            finally:
                context.close()

            incomplete = sum(not route.get("extraccion_completa") for route in active_routes)
            stats = [route["interacciones"] for route in active_routes if "interacciones" in route]
            detected = sum(item["detectadas"] for item in stats)
            captured = sum(item["capturadas"] for item in stats)
            seconds = sum(item["segundos"] for item in stats)
            image_groups = [
                group for route in active_routes if "imagenes" in route
                for group in [route["imagenes"], *route["imagenes_secciones"].values()]
            ]
            image_count = sum(len(group["archivos"]) for group in image_groups)
            image_errors = sum(len(group["errores"]) for group in image_groups)
            rutas_data["extraccion_completa"] = bool(active_routes) and incomplete == 0
            manager.write_manifest(rutas_json_file, rutas_data)
            all_sites_active &= rutas_data["extraccion_completa"]
            print(f"{site_name}: {len(active_routes)} rutas activas, {incomplete} incompletas. "
                  f"Interacciones: {captured}/{detected} capturadas en {seconds:.2f} s. "
                  f"Imágenes: {image_count} guardadas, {image_errors} errores. {rutas_json_file}")

        browser.close()
    return 0 if all_sites_active else 1


if __name__ == "__main__":
    raise SystemExit(main())
