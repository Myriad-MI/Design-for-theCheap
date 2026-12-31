import os
import re
import html
import shutil
import urllib.parse

def normalize_path(raw_path):
    raw_path = raw_path.strip()
    gh_web = re.match(r"^https?://github\.com/[^/]+/[^/]+/(?:blob|raw|tree)/[^/]+/(.+)$", raw_path)
    gh_raw = re.match(r"^https?://raw\.githubusercontent\.com/[^/]+/[^/]+/[^/]+/(.+)$", raw_path)
    if gh_web:
        raw_path = gh_web.group(1)
    elif gh_raw:
        raw_path = gh_raw.group(1)
    return urllib.parse.unquote(raw_path).strip("/")

# 1. Process rename.txt (Files & Folders: Renames, Moves, and DELETE: commands)
if os.path.exists("rename.txt"):
    with open("rename.txt", "r", encoding="utf-8") as f:
        lines = f.readlines()

    remaining_lines = []
    for line in lines:
        clean = line.strip()
        if not clean or clean.startswith("#"):
            remaining_lines.append(line)
            continue

        if clean.upper().startswith("DELETE:"):
            target_path = normalize_path(clean.split(":", 1)[1])
            if target_path and os.path.exists(target_path):
                if os.path.isfile(target_path):
                    os.remove(target_path)
                elif os.path.isdir(target_path):
                    shutil.rmtree(target_path)
            else:
                remaining_lines.append(line)
            continue

        if "->" in clean:
            raw_old, raw_new = [x.strip() for x in clean.split("->", 1)]
            old_path = normalize_path(raw_old)
            has_trailing_slash = raw_new.rstrip().endswith("/")
            new_target = normalize_path(raw_new)

            if old_path and new_target and os.path.exists(old_path):
                if os.path.isdir(old_path):
                    if "/" not in new_target and not has_trailing_slash:
                        new_path = os.path.join(os.path.dirname(old_path), new_target)
                    elif os.path.isdir(new_target) or has_trailing_slash:
                        os.makedirs(new_target, exist_ok=True)
                        new_path = os.path.join(new_target, os.path.basename(old_path))
                    else:
                        parent = os.path.dirname(new_target)
                        if parent:
                            os.makedirs(parent, exist_ok=True)
                        new_path = new_target
                    shutil.move(old_path, new_path)

                elif os.path.isfile(old_path):
                    ext = os.path.splitext(old_path)[1]
                    if os.path.isdir(new_target) or has_trailing_slash:
                        os.makedirs(new_target, exist_ok=True)
                        new_path = os.path.join(new_target, os.path.basename(old_path))
                    elif "/" not in new_target:
                        new_name = new_target if new_target.lower().endswith(ext.lower()) else new_target + ext
                        new_path = os.path.join(os.path.dirname(old_path), new_name)
                    else:
                        dest_dir = os.path.dirname(new_target)
                        dest_name = os.path.basename(new_target)
                        if not dest_name.lower().endswith(ext.lower()):
                            dest_name += ext
                        os.makedirs(dest_dir, exist_ok=True)
                        new_path = os.path.join(dest_dir, dest_name)

                    shutil.move(old_path, new_path)
                else:
                    remaining_lines.append(line)
            else:
                remaining_lines.append(line)
        else:
            remaining_lines.append(line)

    with open("rename.txt", "w", encoding="utf-8") as f:
        f.writelines(remaining_lines)

# 2. Helper functions for gallery titles
exts = (".png", ".jpg", ".jpeg", ".webp")

def smart_title(text):
    clean = text.replace("-", " ").replace("_", " ")
    words = clean.split(" ")
    return " ".join(w if any(c.isupper() for c in w) else w.capitalize() for w in words)

def format_label(name):
    return smart_title(name)

def format_img_title(filename):
    base = os.path.splitext(filename)[0]
    match = re.search(r"[-_]((?:19|20)\d{2}(?:[-_](?:19|20)\d{2})?)$", base)
    if match:
        year_part = match.group(1).replace("_", "-")
        name_part = smart_title(base[:match.start()])
        return f"{name_part} ({year_part})"
    return smart_title(base)

def write_gallery(folder_path, brand_title, depth):
    images = sorted([f for f in os.listdir(folder_path) if f.lower().endswith(exts)])
    if not images:
        readme_path = os.path.join(folder_path, "README.md")
        if os.path.exists(readme_path):
            os.remove(readme_path)
        return 0

    back_link = "../" * depth + "README.md"
    sub_lines = [
        f"# {brand_title} Reference Sheets",
        "",
        f"[← All Brands]({back_link}) &nbsp;•&nbsp; **{len(images)} Sheets**",
        "",
        '<table width="100%">'
    ]

    row = []
    for img in images:
        encoded_img = urllib.parse.quote(img)
        safe_title = html.escape(format_img_title(img))
        ext_label = os.path.splitext(img)[1].lstrip(".").upper()

        cell = (
            f'<td width="33.3%" align="center" valign="top">'
            f'<a href="./{encoded_img}">'
            f'<img src="./{encoded_img}" alt="{safe_title}" width="100%">'
            f'</a><br>'
            f'<b>{safe_title}</b><br>'
            f'<sub>{ext_label} • Full Resolution</sub>'
            f'</td>'
        )
        row.append(cell)
        if len(row) == 3:
            sub_lines.append("  <tr>\n    " + "\n    ".join(row) + "\n  </tr>")
            row = []

    if row:
        while len(row) < 3:
            row.append('<td width="33.3%"></td>')
        sub_lines.append("  <tr>\n    " + "\n    ".join(row) + "\n  </tr>")

    sub_lines.append("</table>")

    with open(os.path.join(folder_path, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(sub_lines))
    return len(images)

# 3. Scan 1-level and 2-level folders
root_lines = [
    "<h6>This repository consists of images made and modified using AI (Gemini & Google AI mode)</h6>",
    "",
    "# CAD Reference Sheets",
    "",
    "Uncompressed, full-resolution reference sheets organized by category and brand. Click any brand below to view its thumbnail gallery.",
    ""
]

top_folders = sorted([d for d in os.listdir(".") if os.path.isdir(d) and not d.startswith(".")])

for top in top_folders:
    direct_count = write_gallery(top, format_label(top), 1)

    sub_folders = sorted([
        s for s in os.listdir(top)
        if os.path.isdir(os.path.join(top, s)) and not s.startswith(".")
    ])

    cat_entries = []
    for sub in sub_folders:
        sub_path = os.path.join(top, sub)
        brand_title = format_label(sub)
        count = write_gallery(sub_path, brand_title, 2)
        if count > 0:
            rel_url = "./" + urllib.parse.quote(top) + "/" + urllib.parse.quote(sub) + "/"
            cat_entries.append("* **[" + brand_title + "](" + rel_url + ")** (" + str(count) + " sheets)")

    if direct_count > 0 or cat_entries:
        root_lines.append("## " + format_label(top))
        root_lines.append("")
        if direct_count > 0:
            brand_title = format_label(top)
            top_url = "./" + urllib.parse.quote(top) + "/"
            root_lines.append("* **[" + brand_title + "](" + top_url + ")** (" + str(direct_count) + " sheets)")
        root_lines.extend(cat_entries)
        root_lines.append("")

root_lines.extend([
    "---",
    "<h6>This repository consists of vehicles in their signature factory launch color. If you want otherwise, use the Master Prompts to create in your own colorways using some of my images!!</h6>"
])

with open("README.md", "w", encoding="utf-8") as f:
    f.write("\n".join(root_lines))
