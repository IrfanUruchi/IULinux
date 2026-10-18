#!/usr/bin/python3
"""Read-only AppStream catalog for IULinux App Store."""

import argparse
import json
import sys


def component_list(box):
    if hasattr(box, "as_array"):
        return list(box.as_array())
    return list(box)


def read_catalog(query, category, limit, installed_only=False, offset=0):
    import gi

    gi.require_version("AppStream", "1.0")
    from gi.repository import AppStream

    pool = AppStream.Pool()

    if not pool.load():
        raise RuntimeError("Unable to load AppStream catalog")

    if query:
        components = component_list(pool.search(query))
    else:
        components = component_list(pool.get_components())

    def display_icon(component, categories):
        # Prefer real AppStream PNGs cached in the ISO. Never fetch remote URLs.
        from pathlib import Path

        cache_root = Path("/var/lib/swcatalog/icons")
        candidates = []
        for icon in component.get_icons() or []:
            filename = icon.get_filename()
            if not filename:
                continue
            try:
                path = Path(filename).resolve(strict=True)
                if not path.is_relative_to(cache_root):
                    continue
                if not path.is_file() or path.suffix.lower() != ".png":
                    continue
                if path.stat().st_size > 1024 * 1024:
                    continue
            except (OSError, RuntimeError, ValueError):
                continue
            rank = 2 if "/64x64/" in str(path) else (1 if "/48x48/" in str(path) else 0)
            candidates.append((rank, path))

        if candidates:
            return max(candidates, key=lambda item: item[0])[1].as_uri()

        # A recognizable themed fallback is better than an invalid stock name.
        for category, themed_icon in (
            ("Graphics", "applications-graphics"),
            ("AudioVideo", "applications-multimedia"),
            ("Development", "applications-development"),
            ("Office", "applications-office"),
            ("Game", "applications-games"),
            ("Network", "applications-internet"),
            ("Education", "applications-education"),
            ("Utility", "applications-utilities"),
        ):
            if category in categories:
                return themed_icon
        return "applications-other"

    # Read installed state once from dpkg. No package operations or elevation.
    # None means the package database could not be queried reliably.
    import subprocess
    installed_names = None
    try:
        report = subprocess.run(
            ["/usr/bin/dpkg-query", "-W", "-f=${Package}\t${Status}\n"],
            capture_output=True, text=True, timeout=6, check=False,
        )
        if report.returncode == 0:
            installed_names = set()
            for line in report.stdout.splitlines():
                package_status = line.split("\t", 1)
                if len(package_status) == 2 and package_status[1] == "install ok installed":
                    installed_names.add(package_status[0])
    except (OSError, subprocess.TimeoutExpired):
        pass

    # Curated applications must actually exist in the local AppStream catalog.
    # These are editorial picks, not promotions or an external recommendations feed.
    featured_priority = {
        name: i for i, name in enumerate((
            "krita", "blender", "kdenlive", "vlc", "inkscape",
            "gimp", "audacity", "obs-studio",
        ))
    }

    def app_description(component):
        from html.parser import HTMLParser
        import re

        class PlainText(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.parts = []

            def handle_starttag(self, tag, attrs):
                if tag in ("p", "br", "li"):
                    self.parts.append("\n")

            def handle_data(self, data):
                self.parts.append(data)

        try:
            parser = PlainText()
            parser.feed(component.get_description() or "")
            plain = "".join(parser.parts)
            plain = re.sub(r"[ \t]+", " ", plain)
            plain = re.sub(r"\n[ \t]*\n+", "\n\n", plain)
            return plain.strip()[:2400]
        except (ValueError, TypeError, AttributeError):
            return ""

    def app_license(component):
        try:
            return str(component.get_project_license() or "")[:240]
        except (AttributeError, ValueError, TypeError):
            return ""

    def app_homepage(component):
        from urllib.parse import urlsplit
        try:
            url = component.get_url(AppStream.UrlKind.HOMEPAGE) or ""
            parsed = urlsplit(url)
            if (parsed.scheme not in ("http", "https") or
                    not parsed.hostname or parsed.username or parsed.password):
                return ""
            return url[:1000]
        except (AttributeError, ValueError, TypeError):
            return ""

    results = []
    component_by_id = {}
    seen = set()

    for component in components:
        # A Store should show desktop apps, not fonts, codecs or runtimes.
        if component.get_kind() != AppStream.ComponentKind.DESKTOP_APP:
            continue

        component_id = component.get_id() or ""
        package = component.get_pkgname() or ""
        name = component.get_name() or ""
        summary = component.get_summary() or ""
        categories = list(component.get_categories() or [])

        if not component_id or not name:
            continue

        # Restrict the initial Store catalog to applications
        # backed by an identifiable distribution package.
        if not package:
            continue

        # Fail closed if the installed-package database is unavailable.
        if installed_only and (installed_names is None or package not in installed_names):
            continue

        if category and category not in categories:
            continue

        if component_id in seen:
            continue

        seen.add(component_id)
        component_by_id[component_id] = component

        results.append({
            "id": component_id,
            "name": name,
            "summary": summary,
            "package": package,
            "categories": categories,
            "icon": display_icon(component, categories),
            "installed": (package in installed_names if installed_names is not None else None),
            "featured": package in featured_priority,
        })

    # Preserve AppStream search relevance where applicable.
    if not query:
        if not category and not installed_only:
            results.sort(key=lambda item: (
                0 if item["featured"] else 1,
                featured_priority.get(item["package"], 999),
                item["name"].casefold(),
            ))
        else:
            results.sort(key=lambda item: item["name"].casefold())

    selected = results[offset:offset + limit]
    # Rich metadata is loaded only for the visible results, never the whole catalog.
    for item in selected:
        component = component_by_id[item["id"]]
        item["description"] = app_description(component)
        item["license"] = app_license(component)
        item["homepage"] = app_homepage(component)
    return {
        "schema_version": 1,
        "provider": "AppStream",
        "query": query,
        "category": category,
        "count": len(selected),
        "results": selected,
        "total_count": len(results),
        "offset": offset,
        "has_more": offset + len(selected) < len(results),
        "read_only": True,
        "installed_state_available": installed_names is not None,
    }


def main():
    parser = argparse.ArgumentParser(
        description="IULinux read-only app catalog"
    )

    parser.add_argument("--search", default="")
    parser.add_argument("--category", default="")
    parser.add_argument("--installed-only", action="store_true")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument(
        "--limit", type=int, default=30
    )

    args = parser.parse_args()

    query = args.search.strip()
    category = args.category.strip()

    if len(query) > 120:
        parser.error("Search is too long")

    if not 1 <= args.limit <= 100:
        parser.error("Limit must be between 1 and 100")

    try:
        result = read_catalog(
            query, category, args.limit, installed_only=args.installed_only,
            offset=max(0, min(args.offset, 1000000))
        )
    except Exception as exc:
        print(
            f"IULinux catalog error: {exc}",
            file=sys.stderr
        )
        return 1

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
