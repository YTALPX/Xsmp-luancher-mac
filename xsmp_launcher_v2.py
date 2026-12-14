def _xsmp_purge_sodium_094(roots):
    import os
    for r in roots:
        if not r or not os.path.isdir(r): continue
        for cur, _, fs in os.walk(r):
            for f in fs:
                fl = f.lower()
                if "sodium" in fl and "0.9.4" in fl and fl.endswith((".jar", ".disabled", ".tmp")):
                    try: os.remove(os.path.join(cur, f))
                    except Exception: pass

def _xsmp_quarantine_nvidium(mods_dir):
    try:
        import os, shutil
        roots = [str(mods_dir)] if mods_dir else []
        mr = os.path.join(os.environ.get("APPDATA", ""), "ModrinthApp", "profiles")
        if os.path.isdir(mr):
            roots.append(mr)
        for r in roots:
            if not os.path.isdir(r):
                continue
            for cur, _, fs in os.walk(r):
                for f in fs:
                    fl = f.lower()
                    if "nvidium" in fl and fl.endswith((".jar", ".disabled", ".tmp")):
                        qd = os.path.join(os.path.dirname(cur), "disabled_mods")
                        os.makedirs(qd, exist_ok=True)
                        dst = os.path.join(qd, f)
                        if os.path.exists(dst):
                            os.remove(dst)
                        shutil.move(os.path.join(cur, f), dst)
    except Exception:
        pass

    try:
        if not mods_dir:
            return
        base = str(mods_dir)
        parent = os.path.dirname(base)
        targets = []
        for c in (base, os.path.join(parent, "mods") if parent else ""):
            if c and os.path.isdir(c) and c not in targets:
                targets.append(c)
        wr = parent if (parent and os.path.isdir(parent)) else base
        if wr and os.path.isdir(wr):
            for r, ds, fs in os.walk(wr):
                if os.path.basename(r).lower() == "mods" and r not in targets:
                    targets.append(r)
        for t in targets:
            qd = os.path.join(os.path.dirname(t), "disabled_mods")
            for f in os.listdir(t):
                fl = f.lower()
                if "nvidium" in fl and fl.endswith((".jar", ".disabled", ".tmp")):
                    os.makedirs(qd, exist_ok=True)
                    dst = os.path.join(qd, f)
                    if os.path.exists(dst):
                        os.remove(dst)
                    shutil.move(os.path.join(t, f), dst)
    except Exception:
        pass


import os
import sys
import json
import uuid
import shutil
import ctypes
import zipfile
import traceback
import urllib.request
import urllib.parse
import urllib.error
import threading
import subprocess

if os.name == "nt":
    _op = subprocess.Popen

    def _hp(*a, **kw):
        si = kw.get("startupinfo") or subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        kw["startupinfo"] = si
        kw["creationflags"] = kw.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        return _op(*a, **kw)

    subprocess.Popen = _hp


def _pick_stable_release(releases, allow_prerelease=False):
    st = [r for r in releases if r.get("version_type") == "release"]
    if st:
        return st[0]
    if allow_prerelease and releases:
        return releases[0]
    raise ValueError("Kararli release bulunamadi.")


def _matches_version_hint(version_number: str, hint: str) -> bool:
    v = (version_number or "").strip().lower()
    h = (hint or "").strip().lower()
    if not h:
        return True
    if h == "0.9.2":
        return ("0.9.2" in v) and ("0.92" not in v.replace("0.9.2", ""))
    return h in v


import tkinter as tk
from tkinter import filedialog
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

APP_TITLE = "Xsmp Launcher"
SUPPORTED_VERSIONS = ["26.2", "1.21.11", "1.21.4", "1.20.4", "1.18.2", "1.16.5", "1.8.9"]
BRIDGE_PORT = 8765

REQUIRED_TEXTUREPACK_URL = ""
REQUIRED_TEXTUREPACK_FILENAME = "XSMP_Zorunlu_Paket.zip"
CUSTOM_SKIN_PACK_NAME = "XSMP_Ozel_Skin_Kozmetik.zip"

PROTECTED_ACCOUNTS = {
    "YTALPX": "alpocuk",
}

COSMETIC_OPTIONS = [
    "Altin Tac",
    "Kirmizi Aura",
    "Golge Izleri",
    "Ates Halesi",
    "Karanlik Boynuzlar",
    "Alevli Ayak Izleri",
    "Kirmizi Xsmp Pelerini",
    "Ejderha Kanatlari",
    "Buz Kristalleri",
    "Yildiz Gozlugu",
    "Pixel Kilic",
    "Nether Alevi Pelerini",
    "Elektrik Arklari",
    "Kristal Kalkan",
    "Zumrut Gozlugu",
    "Siyah Kedi Kulagi",
    "Kozmik Halo",
    "Samuray Maskesi",
    "Buzul Kanatlar",
    "Altin Kalkan",
]

DEFAULT_TASKS = [
    {"id": "t1", "title": "1 kez Oyna butonuna basip oyuna gir", "reward": 50, "done": False},
    {"id": "t2", "title": "Bir surume mod indir veya .jar ekle", "reward": 40, "done": False},
    {"id": "t3", "title": "Skin veya Kozmetik secimini guncelle", "reward": 35, "done": False},
    {"id": "t4", "title": "Xsmp Chat'te mesaj gonder", "reward": 25, "done": False},
]

DEFAULT_FPS_MODS = [
    {"slug": "sodium", "title": "Sodium", "version_hint": "0.9.2", "enabled": True},
    {"slug": "iris-shaders", "title": "Iris Shaders", "version_hint": "1.11.4", "enabled": True},
    {"slug": "lithium", "title": "Lithium", "version_hint": "", "enabled": True},
    {"slug": "ferritecore", "title": "FerriteCore", "version_hint": "", "enabled": True},
]

BASE_DIR = os.path.join(os.path.expanduser("~"), ".xsmp_launcher")
MC_DIR = os.path.join(BASE_DIR, "minecraft")
INSTANCES_DIR = os.path.join(BASE_DIR, "instances")
LEGACY_VERSION_MODS_DIR = os.path.join(BASE_DIR, "version_mods")
LEGACY_MODS_BASE_DIR = os.path.join(MC_DIR, "mods")
_xsmp_quarantine_nvidium(LEGACY_MODS_BASE_DIR)
MODS_QUARANTINE_DIR = os.path.join(BASE_DIR, "mods_quarantine")
SKINS_DIR = os.path.join(BASE_DIR, "skins")
PROFILES_FILE = os.path.join(BASE_DIR, "profiles.json")
ERROR_LOG_FILE = os.path.join(BASE_DIR, "launcher_error.log")

BG_DARK = "#100e0f"
SIDEBAR_BG = "#161213"
PANEL_BG = "#1d1718"
CARD_BG = "#2b1e1f"
CARD_HOVER = "#3d292b"
HERO_BG = "#5e0e0e"
MC_RED = "#e02b2b"
MC_RED_HOVER = "#bd1e1e"
TEXT_MAIN = "#ffffff"
TEXT_MUTED = "#c4b2b3"


def sanitize_slug(name: str) -> str:
    cleaned = "".join(c if c.isalnum() or c in "._- " else "_" for c in str(name or "").strip())
    cleaned = "_".join(cleaned.split())
    return cleaned[:48] or "instance"


def log_fatal(exc_text: str):
    try:
        os.makedirs(BASE_DIR, exist_ok=True)
        with open(ERROR_LOG_FILE, "a", encoding="utf-8") as f:
            f.write("\n--- HATA ---\n" + exc_text + "\n")
    except Exception:
        pass


try:
    import customtkinter as ctk
    import minecraft_launcher_lib
except Exception:
    log_fatal(traceback.format_exc())
    root = tk.Tk()
    root.title("Eksik Modul Hatasi")
    root.geometry("520x240")
    tk.Label(
        root,
        text="Gerekli kutuphane eksik!\nCMD acip su komutu calistir:\n\npip install customtkinter minecraft-launcher-lib pillow",
        font=("Segoe UI", 11),
        padx=16,
        pady=20,
    ).pack()
    root.mainloop()
    sys.exit(1)

if sys.platform == "win32":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Xsmp.Launcher.App.1")
    except Exception:
        pass


def _build_modrinth_url_candidates(file_obj: dict, project_slug: str, version_id: str, filename: str) -> list[str]:
    urls = []
    raw_url = (file_obj or {}).get("url")
    if raw_url:
        urls.append(raw_url)
    hashes = (file_obj or {}).get("hashes") or {}
    sha1 = hashes.get("sha1")
    if sha1 and filename:
        urls.append(f"https://cdn.modrinth.com/data/{project_slug}/versions/{version_id}/{urllib.parse.quote(filename)}")
    out = []
    for u in urls:
        if u not in out:
            out.append(u)
    return out


class XsmpLauncherApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        for d in (MC_DIR, INSTANCES_DIR, MODS_QUARANTINE_DIR, SKINS_DIR):
            os.makedirs(d, exist_ok=True)

        ctk.set_appearance_mode("dark")
        self.title(APP_TITLE)
        self.geometry("1220x720")
        self.minsize(1060, 660)
        self.configure(fg_color=BG_DARK)

        self.logo_small_ctk = None
        self.logo_hero_ctk = None
        self.logo_tk_small = None
        self.logo_tk_hero = None
        self.skin_preview_ctk = None
        self._load_xsmp_brand_images()
        self.apply_xsmp_icon(self)
        self.after(150, lambda: self.apply_xsmp_icon(self))

        self.profiles_data = self.load_profiles()
        self.active_instance_id = self._get_active_instance_id()
        self._ensure_default_instances()
        self._migrate_legacy_version_mods()

        self.is_launching = False
        self.is_downloading_rp = False
        self.selected_friend = self.profiles_data["friends"][0] if self.profiles_data.get("friends") else "Genel"
        self._bootstrap_bundled_texturepacks()
        self.all_versions = [{"id": v, "type": "release"} for v in SUPPORTED_VERSIONS]
        self._ver_popup = None
        self._modrinth_search_results = []

        self.tab_frames = {}
        self.top_tab_buttons = {}
        self.tab_var = tk.StringVar(value="Oyna")

        _xsmp_purge_sodium_094([BASE_DIR, MC_DIR, INSTANCES_DIR, LEGACY_VERSION_MODS_DIR, LEGACY_MODS_BASE_DIR])
        self.after(300, lambda: _xsmp_purge_sodium_094([BASE_DIR, MC_DIR, INSTANCES_DIR, LEGACY_VERSION_MODS_DIR, LEGACY_MODS_BASE_DIR]))
        self.build_ui()
        self.refresh_profile_list()
        self.refresh_instances_ui()
        self.refresh_installed_mods()
        self.refresh_skin_preview()
        self.refresh_resourcepacks_ui()
        self.refresh_shaders_ui()
        self.refresh_friends_ui()
        self.refresh_chat_ui()
        self.refresh_tasks_ui()
        self.refresh_xsp_labels()
        self.start_local_bridge_server()
        self._load_versions_bg()
        self.search_modrinth_mods()

    def _default_instances(self):
        return [
            {
                "id": "fabric-26.2",
                "name": "Fabric 26.2",
                "version": "26.2",
                "loader": "fabric",
                "fabric_version": "",
                "required_texturepack": "",
                "disabled_mods": [],
            },
            {
                "id": "fabric-1.21.11",
                "name": "Fabric 1.21.11",
                "version": "1.21.11",
                "loader": "fabric",
                "fabric_version": "",
                "required_texturepack": "",
                "disabled_mods": [],
            },
        ]

    def _ensure_default_instances(self):
        instances = self.profiles_data.get("instances")
        if not isinstance(instances, list) or not instances:
            instances = self._default_instances()
            self.profiles_data["instances"] = instances

        existing_ids = {str(i.get("id")) for i in instances}
        for d in self._default_instances():
            if d["id"] not in existing_ids:
                instances.append(d)

        for inst in instances:
            inst_dir = self._get_instance_dir(inst["id"])
            for sub in ("mods", "resourcepacks", "shaderpacks", "config"):
                os.makedirs(os.path.join(inst_dir, sub), exist_ok=True)
            inst.setdefault("loader", "fabric")
            inst.setdefault("fabric_version", "")
            inst.setdefault("required_texturepack", "")
            inst.setdefault("disabled_mods", [])

        active_id = str(self.profiles_data.get("active_instance") or "").strip()
        if not any(str(i.get("id")) == active_id for i in instances):
            ver = str(self.profiles_data.get("version") or "26.2")
            match = next((i["id"] for i in instances if str(i.get("version")) == ver), instances[0]["id"])
            self.profiles_data["active_instance"] = match
        self.save_profiles()

    def _get_active_instance_id(self) -> str:
        instances = self.profiles_data.get("instances") or []
        active_id = str(self.profiles_data.get("active_instance") or "").strip()
        for inst in instances:
            if str(inst.get("id")) == active_id:
                return active_id
        return str(instances[0]["id"]) if instances else "fabric-26.2"

    def _get_instance(self, inst_id: str | None = None) -> dict:
        target_id = inst_id or getattr(self, "active_instance_id", None) or self._get_active_instance_id()
        for inst in self.profiles_data.get("instances") or []:
            if str(inst.get("id")) == str(target_id):
                return inst
        inst = self._default_instances()[0]
        self.profiles_data.setdefault("instances", []).append(inst)
        return inst

    def _get_instance_dir(self, inst_id: str | None = None) -> str:
        fallback_id = getattr(self, "active_instance_id", None) or self._get_active_instance_id()
        target_id = sanitize_slug(inst_id or fallback_id)
        d = os.path.join(INSTANCES_DIR, target_id)
        for sub in ("mods", "resourcepacks", "shaderpacks", "config"):
            os.makedirs(os.path.join(d, sub), exist_ok=True)
        return d

    def _get_instance_mods_dir(self, inst_id: str | None = None) -> str:
        return os.path.join(self._get_instance_dir(inst_id), "mods")

    def _get_instance_rp_dir(self, inst_id: str | None = None) -> str:
        return os.path.join(self._get_instance_dir(inst_id), "resourcepacks")

    def _get_instance_shader_dir(self, inst_id: str | None = None) -> str:
        return os.path.join(self._get_instance_dir(inst_id), "shaderpacks")

    def _migrate_legacy_version_mods(self):
        if os.path.isdir(LEGACY_VERSION_MODS_DIR):
            for inst in self.profiles_data.get("instances") or []:
                ver = str(inst.get("version") or "")
                safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in ver)
                old_dir = os.path.join(LEGACY_VERSION_MODS_DIR, safe)
                if not os.path.isdir(old_dir):
                    continue
                dst_dir = self._get_instance_mods_dir(inst["id"])
                for fn in os.listdir(old_dir):
                    if fn.endswith(".jar"):
                        src = os.path.join(old_dir, fn)
                        dst = os.path.join(dst_dir, fn)
                        if os.path.isfile(src) and not os.path.exists(dst):
                            shutil.copy2(src, dst)

    def create_custom_instance(self):
        name = self.ask_input_modal("Yeni Surum Olustur", "Profil adi:", "Fabric-26.2-Modlu")
        if not name or not name.strip():
            return
        ver = self.ask_input_modal("Minecraft Surumu", "Surum (orn: 26.2, 1.21.11):", "26.2")
        if not ver or not ver.strip():
            return
        loader = (self.ask_input_modal("Loader", "fabric veya vanilla:", "fabric") or "fabric").strip().lower()
        if loader not in ("fabric", "vanilla", "forge", "neoforge", "quilt"):
            loader = "fabric"
        base_slug = sanitize_slug(f"{loader}-{ver.strip()}-{name.strip()}")
        existing_ids = {str(i.get("id")) for i in self.profiles_data.get("instances") or []}
        inst_id = base_slug
        n = 2
        while inst_id in existing_ids:
            inst_id = f"{base_slug}_{n}"
            n += 1
        new_inst = {
            "id": inst_id,
            "name": name.strip(),
            "version": ver.strip(),
            "loader": loader,
            "fabric_version": "",
            "required_texturepack": "",
            "disabled_mods": [],
        }
        self.profiles_data.setdefault("instances", []).append(new_inst)
        self._get_instance_dir(inst_id)
        self.select_instance(inst_id)

    def select_instance(self, inst_id: str):
        inst = self._get_instance(inst_id)
        self.active_instance_id = str(inst["id"])
        self.profiles_data["active_instance"] = self.active_instance_id
        self.profiles_data["version"] = str(inst.get("version") or "26.2")
        use_fabric = str(inst.get("loader") or "fabric").lower() == "fabric"
        self.profiles_data["use_fabric"] = use_fabric
        if hasattr(self, "fabric_var"):
            self.fabric_var.set(use_fabric)
        self.save_profiles()
        self._bootstrap_bundled_texturepacks()
        self.ver_btn.configure(text=f"{inst['version']} v")
        self._refresh_quick_ver_buttons()
        if hasattr(self, "active_inst_lbl"):
            self.active_inst_lbl.configure(text=f"Aktif: {inst['name']} ({inst['loader']} {inst['version']})")
        if hasattr(self, "mod_ver_menu"):
            self.mod_ver_menu.set(str(inst["version"]))
        if hasattr(self, "mod_loader_menu"):
            self.mod_loader_menu.set(str(inst["loader"]))
        self.refresh_instances_ui()
        self.refresh_installed_mods()
        self.refresh_resourcepacks_ui()
        self.refresh_shaders_ui()
        self.search_modrinth_mods()

    def delete_instance(self, inst_id: str):
        instances = self.profiles_data.get("instances") or []
        if len(instances) <= 1:
            return
        self.profiles_data["instances"] = [i for i in instances if str(i.get("id")) != str(inst_id)]
        shutil.rmtree(os.path.join(INSTANCES_DIR, sanitize_slug(inst_id)), ignore_errors=True)
        self.select_instance(str(self.profiles_data["instances"][0]["id"]))

    def refresh_instances_ui(self):
        if not hasattr(self, "instances_list_frame"):
            return
        for w in self.instances_list_frame.winfo_children():
            w.destroy()
        instances = self.profiles_data.get("instances") or []
        for inst in instances:
            iid = str(inst.get("id"))
            is_act = iid == self.active_instance_id
            mod_count = len([f for f in os.listdir(self._get_instance_mods_dir(iid)) if f.endswith(".jar")])
            row = ctk.CTkFrame(
                self.instances_list_frame,
                fg_color=CARD_BG,
                border_width=1 if is_act else 0,
                border_color=MC_RED if is_act else CARD_BG,
                corner_radius=8,
            )
            row.pack(fill="x", padx=4, pady=3)
            row.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(
                row,
                text=f"{'* ' if is_act else ''}{inst.get('name')}  •  {inst.get('loader', 'fabric').upper()} {inst.get('version')}  •  {mod_count} mod",
                font=ctk.CTkFont(size=12, weight="bold" if is_act else "normal"),
                text_color="#4ade80" if is_act else TEXT_MAIN,
                anchor="w",
            ).grid(row=0, column=0, sticky="w", padx=10, pady=7)
            btns = ctk.CTkFrame(row, fg_color="transparent")
            btns.grid(row=0, column=1, padx=6, pady=4)
            ctk.CTkButton(
                btns,
                text="Aktif" if is_act else "Sec",
                width=56,
                height=26,
                fg_color="#166534" if is_act else MC_RED,
                command=lambda k=iid: self.select_instance(k),
            ).pack(side="left", padx=2)
            ctk.CTkButton(
                btns,
                text="Klasor",
                width=58,
                height=26,
                fg_color=PANEL_BG,
                command=lambda k=iid: self._open_dir(self._get_instance_dir(k)),
            ).pack(side="left", padx=2)
            if len(instances) > 1:
                ctk.CTkButton(
                    btns,
                    text="Sil",
                    width=42,
                    height=26,
                    fg_color="#5c1111",
                    command=lambda k=iid: self.delete_instance(k),
                ).pack(side="left", padx=2)

    def _get_search_dirs(self):
        script_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
        meipass = getattr(sys, "_MEIPASS", "")
        exe_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else ""
        return [
            d
            for d in [
                meipass,
                exe_dir,
                script_dir,
                os.path.join(script_dir, "texturepacks"),
                os.path.join(exe_dir, "texturepacks") if exe_dir else "",
                os.getcwd(),
                os.path.join(os.path.expanduser("~"), "Downloads"),
                os.path.join(os.path.expanduser("~"), "Desktop"),
                os.path.join(os.path.expanduser("~"), "Pictures"),
                BASE_DIR,
            ]
            if d
        ]

    def _bootstrap_bundled_texturepacks(self):
        rp_dir = self._get_instance_rp_dir()
        os.makedirs(rp_dir, exist_ok=True)
        copied = []
        seen = set()
        for d in self._get_search_dirs():
            if os.path.abspath(d) == os.path.abspath(rp_dir) or not os.path.isdir(d):
                continue
            try:
                for fn in sorted(os.listdir(d)):
                    if not fn.lower().endswith(".zip") or fn == CUSTOM_SKIN_PACK_NAME:
                        continue
                    src = os.path.join(d, fn)
                    if not os.path.isfile(src) or os.path.getsize(src) == 0:
                        continue
                    if any(k in fn.lower() for k in ("texture", "pack", "doku", "xsmp", "resource", "rp")):
                        dst = os.path.join(rp_dir, fn)
                        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                            shutil.copy2(src, dst)
                        if fn not in seen:
                            seen.add(fn)
                            copied.append(fn)
            except Exception:
                pass
        inst = self._get_instance()
        packs = self._available_texturepacks()
        if packs:
            saved = str(inst.get("required_texturepack") or self.profiles_data.get("required_texturepack") or "").strip()
            chosen = saved if saved in packs else (copied[0] if copied else packs[0])
            inst["required_texturepack"] = chosen
            self.profiles_data["required_texturepack"] = chosen
            self.save_profiles()
            self._apply_mandatory_texturepack_to_options(chosen)

    def _find_source_logo_image(self):
        for d in self._get_search_dirs():
            if not os.path.isdir(d):
                continue
            for name in (
                "Gemini_Generated_Image_6y8tom6y8tom6y8t.jpeg",
                "xsmp_logo.png",
                "xsmp_logo.jpg",
            ):
                p = os.path.join(d, name)
                if os.path.exists(p) and os.path.getsize(p) > 0:
                    return p
        return None

    def _load_xsmp_brand_images(self):
        src_path = self._find_source_logo_image()
        png_path = os.path.join(BASE_DIR, "xsmp_logo.png")
        ico_path = os.path.join(BASE_DIR, "xsmp_icon.ico")
        try:
            from PIL import Image, ImageDraw, ImageFont, ImageTk

            if src_path:
                img = Image.open(src_path).convert("RGBA")
            else:
                img = Image.new("RGBA", (256, 256), (24, 14, 16, 255))
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle(
                    [14, 14, 242, 242],
                    radius=36,
                    fill=(94, 14, 14, 255),
                    outline=(224, 43, 43, 255),
                    width=8,
                )
                draw.rounded_rectangle([42, 54, 214, 202], radius=24, fill=(16, 14, 15, 255))
                font = ImageFont.load_default()
                draw.text((88, 114), "XSMP", fill=(255, 255, 255, 255), font=font)

            img.save(png_path, format="PNG")
            img.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128)])
            s_img = img.resize((52, 52), Image.Resampling.NEAREST)
            h_img = img.resize((220, 220), Image.Resampling.NEAREST)
            self.logo_small_ctk = ctk.CTkImage(light_image=s_img, dark_image=s_img, size=(52, 52))
            self.logo_hero_ctk = ctk.CTkImage(light_image=h_img, dark_image=h_img, size=(220, 220))
            self.logo_tk_small = ImageTk.PhotoImage(s_img)
            self.logo_tk_hero = ImageTk.PhotoImage(h_img)
        except Exception:
            log_fatal(traceback.format_exc())

    def apply_xsmp_icon(self, win):
        ico_path = os.path.join(BASE_DIR, "xsmp_icon.ico")
        if sys.platform.startswith("linux") or sys.platform == "darwin":
            try:
                from PIL import Image, ImageTk
                png = os.path.join(BASE_DIR, "xsmp_logo.png")
                if os.path.exists(png):
                    im = Image.open(png).convert("RGBA").resize((64, 64), Image.Resampling.NEAREST)
                    win._xsmp_icon_ref = ImageTk.PhotoImage(im)
                    win.iconphoto(True, win._xsmp_icon_ref)
                    win.after(400, lambda: win.iconphoto(True, win._xsmp_icon_ref))
            except Exception:
                pass
            return
        if os.path.exists(ico_path) and os.path.getsize(ico_path) > 0:
            try:
                win.wm_iconbitmap(ico_path)
            except Exception:
                pass
            try:
                win.iconbitmap(default=ico_path)
            except Exception:
                pass
        try:
            if self.logo_tk_small is not None:
                win.iconphoto(True, self.logo_tk_small)
        except Exception:
            pass

    def start_local_bridge_server(self):
        ref = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                p = urlparse(self.path)
                tab = (parse_qs(p.query).get("tab") or [""])[0].strip().lower()
                if p.path == "/open":
                    if tab == "chat":
                        ref.after(0, lambda: ref.focus_tab_from_game("Xsmp Chat"))
                    elif tab in ("cosmetics", "skin"):
                        ref.after(0, lambda: ref.focus_tab_from_game("Skin & Kozmetik"))
                    elif tab in ("xsp", "tasks"):
                        ref.after(0, lambda: ref.focus_tab_from_game("XSP & Gorev"))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK")

            def log_message(self, *args):
                pass

        def serve():
            try:
                HTTPServer(("127.0.0.1", BRIDGE_PORT), Handler).serve_forever()
            except Exception:
                pass

        threading.Thread(target=serve, daemon=True).start()

    def focus_tab_from_game(self, tab_name: str):
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except Exception:
            pass
        self.switch_main_tab(tab_name)

    def ask_input_modal(self, title, prompt_text, default_value="", is_password=False):
        res = {"val": None}
        dlg = ctk.CTkToplevel(self)
        dlg.title(title)
        dlg.geometry("420x200")
        dlg.configure(fg_color=PANEL_BG)
        dlg.grab_set()
        self.apply_xsmp_icon(dlg)
        ctk.CTkLabel(dlg, text=prompt_text, wraplength=380).pack(pady=(20, 10), padx=16)
        ent = ctk.CTkEntry(dlg, width=330, show="*" if is_password else "")
        if default_value and not is_password:
            ent.insert(0, default_value)
        ent.pack(pady=(0, 14))
        ent.focus()

        def ok():
            res["val"] = ent.get()
            dlg.destroy()

        ctk.CTkButton(dlg, text="Tamam", fg_color=MC_RED, command=ok).pack()
        dlg.bind("<Return>", lambda _e: ok())
        self.wait_window(dlg)
        return res["val"]

    def verify_account_password_if_needed(self, username: str) -> bool:
        req = PROTECTED_ACCOUNTS.get(str(username or "").strip())
        if not req:
            return True
        pw = self.ask_input_modal("Hesap Sifresi", f"'{username}' sifresi:", "", is_password=True)
        return pw == req

    def load_profiles(self):
        default = {
            "active": "FREE:XsmpOyuncu",
            "accounts": ["XsmpOyuncu", "YTALPX"],
            "offline_name": "XsmpOyuncu",
            "ram_gb": 10,
            "version": "26.2",
            "active_instance": "fabric-26.2",
            "instances": self._default_instances(),
            "use_fabric": True,
            "fps_boost": True,
            "fps_mods": [dict(m) for m in DEFAULT_FPS_MODS],
            "fullscreen": False,
            "xsp": 100,
            "tasks": [dict(t) for t in DEFAULT_TASKS],
            "required_texturepack": "",
            "skin_path": "",
            "skin_slim": False,
            "cosmetics": ["Altin Tac", "Kirmizi Xsmp Pelerini"],
            "friends": ["Genel", "XsmpDostu"],
            "chat_messages": {},
        }
        if os.path.exists(PROFILES_FILE):
            try:
                with open(PROFILES_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    for k, v in default.items():
                        data.setdefault(k, v)
                    for fm in data.get("fps_mods") or []:
                        if str(fm.get("slug", "")).strip().lower() == "iris":
                            fm["slug"] = "iris-shaders"
                        if str(fm.get("slug", "")).strip().lower() == "sodium":
                            fm["version_hint"] = "0.9.2"
                    return data
            except Exception:
                pass
        return default

    def save_profiles(self):
        with open(PROFILES_FILE, "w", encoding="utf-8") as f:
            json.dump(self.profiles_data, f, ensure_ascii=False, indent=2)

    def add_xsp(self, amount: int, reason: str = ""):
        self.profiles_data["xsp"] = max(0, int(self.profiles_data.get("xsp", 0)) + int(amount))
        self.save_profiles()
        self.refresh_xsp_labels()
        if reason:
            self.set_status(f"+{amount} XSP ({reason})")

    def complete_task_by_id(self, task_id: str):
        for t in self.profiles_data.get("tasks") or []:
            if t.get("id") == task_id and not t.get("done"):
                t["done"] = True
                self.add_xsp(int(t.get("reward", 25)), t.get("title", ""))
                self.refresh_tasks_ui()
                return

    def add_custom_task(self):
        title = self.ask_input_modal("Yeni XSP Gorevi", "Gorev adi:", "")
        if title and title.strip():
            self.profiles_data.setdefault("tasks", []).append(
                {"id": f"task_{uuid.uuid4().hex[:8]}", "title": title.strip(), "reward": 50, "done": False}
            )
            self.save_profiles()
            self.refresh_tasks_ui()

    def edit_task_item(self, task_id: str):
        for t in self.profiles_data.get("tasks") or []:
            if t.get("id") == task_id:
                nt = self.ask_input_modal("Duzenle", "Yeni metin:", str(t.get("title", "")))
                if nt and nt.strip():
                    t["title"] = nt.strip()
                    self.save_profiles()
                    self.refresh_tasks_ui()
                return

    def delete_task_item(self, task_id: str):
        self.profiles_data["tasks"] = [t for t in (self.profiles_data.get("tasks") or []) if t.get("id") != task_id]
        self.save_profiles()
        self.refresh_tasks_ui()

    def refresh_xsp_labels(self):
        bal = int(self.profiles_data.get("xsp", 0))
        for attr, prefix in (("xsp_badge_lbl", ""), ("hero_xsp_lbl", "XSMP Parasi: "), ("task_xsp_total_lbl", "Bakiye: ")):
            if hasattr(self, attr):
                getattr(self, attr).configure(text=f"{prefix}{bal} XSP")

    def refresh_tasks_ui(self):
        if not hasattr(self, "tasks_list_frame"):
            return
        for w in self.tasks_list_frame.winfo_children():
            w.destroy()
        for t in self.profiles_data.get("tasks") or []:
            row = ctk.CTkFrame(self.tasks_list_frame, fg_color=CARD_BG)
            row.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(row, text=f"{t.get('title')} (+{t.get('reward', 0)} XSP)").pack(side="left", padx=10, pady=6)
            if not t.get("done"):
                ctk.CTkButton(row, text="Tamamla", width=70, fg_color=MC_RED, command=lambda k=t["id"]: self.complete_task_by_id(k)).pack(side="right", padx=4)

    def get_active_username(self) -> str:
        act = str(self.profiles_data.get("active") or "FREE:XsmpOyuncu")
        return act.split(":", 1)[1].strip() if ":" in act else act

    def quick_switch_or_add_account(self, raw_name=None):
        name = (raw_name if raw_name is not None else self.ask_input_modal("Hesap", "Kullanici adi:", "") or "").strip()
        if not name or not self.verify_account_password_if_needed(name):
            return
        accs = self.profiles_data.setdefault("accounts", [])
        if name not in accs:
            accs.append(name)
        self.profiles_data["active"] = f"FREE:{name}"
        self.save_profiles()
        self.refresh_profile_list()

    def quick_switch_from_entry(self):
        if hasattr(self, "quick_acc_entry") and self.quick_acc_entry.get().strip():
            self.quick_switch_or_add_account(self.quick_acc_entry.get().strip())

    def set_status(self, text: str):
        if hasattr(self, "status_label"):
            self.status_label.configure(text=text)

    def _build_custom_skin_and_cosmetic_pack(self, rp_dir: str | None = None):
        target_rp = rp_dir or self._get_instance_rp_dir()
        os.makedirs(target_rp, exist_ok=True)
        pack_zip_path = os.path.join(target_rp, CUSTOM_SKIN_PACK_NAME)
        try:
            from PIL import Image
            skin_path = str(self.profiles_data.get("skin_path") or "").strip()
            skin_img = Image.open(skin_path).convert("RGBA").resize((64, 64), Image.Resampling.NEAREST) if os.path.isfile(skin_path) else Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            tmp = os.path.join(BASE_DIR, "tmp_skin_pack")
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp, exist_ok=True)
            sp = os.path.join(tmp, "skin.png")
            skin_img.save(sp, format="PNG")
            with zipfile.ZipFile(pack_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("pack.mcmeta", json.dumps({"pack": {"pack_format": 34, "description": "XSMP Skin"}}))
                zf.write(sp, "assets/minecraft/textures/entity/steve.png")
            shutil.rmtree(tmp, ignore_errors=True)
            return CUSTOM_SKIN_PACK_NAME
        except Exception:
            return None

    def _available_texturepacks(self):
        rp_dir = self._get_instance_rp_dir()
        return [
            fn for fn in sorted(os.listdir(rp_dir))
            if fn != CUSTOM_SKIN_PACK_NAME and os.path.isfile(os.path.join(rp_dir, fn)) and fn.lower().endswith(".zip")
        ]

    def _get_required_texturepack(self):
        packs = self._available_texturepacks()
        if not packs:
            self._bootstrap_bundled_texturepacks()
            packs = self._available_texturepacks()
        if not packs:
            return None
        inst = self._get_instance()
        saved = str(inst.get("required_texturepack") or self.profiles_data.get("required_texturepack") or "").strip()
        chosen = saved if saved in packs else packs[0]
        inst["required_texturepack"] = chosen
        self.profiles_data["required_texturepack"] = chosen
        self.save_profiles()
        return chosen

    def _apply_mandatory_texturepack_to_options(self, pack_name: str):
        inst_dir = self._get_instance_dir()
        rp_dir = self._get_instance_rp_dir()
        custom_pack = self._build_custom_skin_and_cosmetic_pack(rp_dir)
        entries = [f'"file/{pack_name}"']
        if custom_pack:
            entries.append(f'"file/{custom_pack}"')
        rp_line = f"resourcePacks:[{','.join(entries)}]"
        opt_path = os.path.join(inst_dir, "options.txt")
        lines = []
        if os.path.exists(opt_path):
            with open(opt_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = [l for l in f.read().splitlines() if not l.startswith("resourcePacks:")]
        lines.append(rp_line)
        with open(opt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def download_required_texturepack(self):
        if self.is_downloading_rp:
            return
        self.is_downloading_rp = True
        rp_dir = self._get_instance_rp_dir()

        def worker():
            try:
                os.makedirs(rp_dir, exist_ok=True)
                facets = json.dumps([["project_type:resourcepack"]])
                url = "https://api.modrinth.com/v2/search?" + urllib.parse.urlencode({"query": "faithful", "facets": facets, "limit": "3"})
                req = urllib.request.Request(url, headers={"User-Agent": "XsmpLauncher/2.2"})
                with urllib.request.urlopen(req, timeout=12) as r:
                    hits = (json.loads(r.read().decode("utf-8", errors="ignore")) or {}).get("hits") or []
                for h in hits:
                    pid = h.get("project_id") or h.get("slug")
                    if not pid:
                        continue
                    v_url = f"https://api.modrinth.com/v2/project/{urllib.parse.quote(str(pid))}/version"
                    with urllib.request.urlopen(urllib.request.Request(v_url, headers={"User-Agent": "XsmpLauncher/2.2"}), timeout=12) as vr:
                        vlist = json.loads(vr.read().decode("utf-8", errors="ignore")) or []
                    for v in vlist:
                        files = v.get("files") or []
                        fobj = next((x for x in files if x.get("primary")), files[0] if files else None)
                        if fobj and fobj.get("url"):
                            fn = fobj.get("filename") or REQUIRED_TEXTUREPACK_FILENAME
                            dst = os.path.join(rp_dir, fn)
                            with urllib.request.urlopen(urllib.request.Request(fobj["url"], headers={"User-Agent": "XsmpLauncher/2.2"}), timeout=30) as dr, open(dst, "wb") as out:
                                shutil.copyfileobj(dr, out)
                            if zipfile.is_zipfile(dst):
                                self.after(0, lambda n=fn: self.set_mandatory_texturepack(n))
                                return
                raise RuntimeError("Paket indirilemedi.")
            except Exception as e:
                self.after(0, lambda err=str(e): self.set_status(f"TexturePack hatasi: {err}"))
            finally:
                self.is_downloading_rp = False

        threading.Thread(target=worker, daemon=True).start()

    def _load_versions_bg(self):
        def worker():
            try:
                vlist = minecraft_launcher_lib.utils.get_version_list()
                rels = [v for v in vlist if isinstance(v, dict) and v.get("type") == "release" and v.get("id")]
                if rels:
                    self.all_versions = rels
                    self.after(0, lambda: self._sync_version_widgets(self._get_version_choices()))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _get_version_choices(self):
        out = []
        for x in ["26.2", "1.21.11"] + SUPPORTED_VERSIONS + [v["id"] for v in self.all_versions if isinstance(v, dict) and v.get("id")]:
            if str(x) not in out:
                out.append(str(x))
        return out

    def _sync_version_widgets(self, choices):
        if hasattr(self, "mod_ver_menu"):
            self.mod_ver_menu.configure(values=choices)

    def toggle_version_popup(self):
        if self._ver_popup is not None and self._ver_popup.winfo_exists():
            self.close_version_popup()
            return
        self.update_idletasks()
        bx, by = self.ver_btn.winfo_rootx(), self.ver_btn.winfo_rooty()
        pop = tk.Toplevel(self)
        pop.overrideredirect(True)
        pop.attributes("-topmost", True)
        pop.geometry(f"225x265+{max(8, bx)}+{max(8, by - 271)}")
        self._ver_popup = pop
        outer = ctk.CTkFrame(pop, fg_color=PANEL_BG, border_width=1, border_color=MC_RED)
        outer.pack(fill="both", expand=True)
        scroll = ctk.CTkScrollableFrame(outer, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=6, pady=6)
        for inst in self.profiles_data.get("instances") or []:
            ctk.CTkButton(
                scroll,
                text=f"{inst.get('name')} ({inst.get('version')})",
                height=26,
                fg_color=MC_RED if inst["id"] == self.active_instance_id else CARD_BG,
                command=lambda k=inst["id"]: (self.select_instance(k), self.close_version_popup()),
            ).pack(fill="x", pady=2)

    def close_version_popup(self):
        if self._ver_popup is not None:
            try:
                if self._ver_popup.winfo_exists():
                    self._ver_popup.destroy()
            except Exception:
                pass
            self._ver_popup = None

    def _refresh_quick_ver_buttons(self):
        cur = str(self._get_instance().get("version", "26.2"))
        if hasattr(self, "qver_262_btn"):
            self.qver_262_btn.configure(fg_color=MC_RED if cur == "26.2" else CARD_BG)
        if hasattr(self, "qver_12111_btn"):
            self.qver_12111_btn.configure(fg_color=MC_RED if cur == "1.21.11" else CARD_BG)

    def build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=256, corner_radius=0, fg_color=SIDEBAR_BG)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(5, weight=1)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 8))
        if self.logo_small_ctk:
            ctk.CTkLabel(brand, image=self.logo_small_ctk, text="").pack(side="left", padx=(0, 10))
        ctk.CTkLabel(brand, text="XSMP LAUNCHER", font=ctk.CTkFont(size=18, weight="bold")).pack(side="left")

        ed = ctk.CTkFrame(self.sidebar, fg_color=PANEL_BG, border_width=1, border_color=MC_RED)
        ed.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 10))
        ctk.CTkLabel(ed, text="Java Edition", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=10, pady=8)
        self.xsp_badge_lbl = ctk.CTkLabel(ed, text=f"{int(self.profiles_data.get('xsp', 100))} XSP", text_color="#fde68a")
        self.xsp_badge_lbl.pack(side="right", padx=10)

        qr = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        qr.grid(row=3, column=0, sticky="ew", padx=14, pady=(0, 6))
        qr.grid_columnconfigure(0, weight=1)
        self.quick_acc_entry = ctk.CTkEntry(qr, placeholder_text="Kullanici adi...", height=32)
        self.quick_acc_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ctk.CTkButton(qr, text="Gec", width=48, fg_color=MC_RED, command=self.quick_switch_from_entry).grid(row=0, column=1)

        ctk.CTkButton(self.sidebar, text="Hesaba Gir / Ekle", fg_color=CARD_BG, command=lambda: self.quick_switch_or_add_account(None)).grid(
            row=4, column=0, sticky="ew", padx=14, pady=(0, 8)
        )

        self.profile_list_frame = ctk.CTkScrollableFrame(self.sidebar, fg_color=PANEL_BG)
        self.profile_list_frame.grid(row=5, column=0, sticky="nsew", padx=14)

        bot = ctk.CTkFrame(self.sidebar, fg_color=PANEL_BG)
        bot.grid(row=6, column=0, sticky="ew", padx=14, pady=12)
        cur_ram = int(self.profiles_data.get("ram_gb", 10))
        self.ram_lbl = ctk.CTkLabel(bot, text=f"RAM: {cur_ram} GB", text_color="#ff7a7a")
        self.ram_lbl.pack(anchor="w", padx=10, pady=(6, 0))
        self.ram_slider = ctk.CTkSlider(bot, from_=2, to=16, number_of_steps=14, progress_color=MC_RED, command=self.on_ram_changed)
        self.ram_slider.set(cur_ram)
        self.ram_slider.pack(fill="x", padx=10, pady=6)

        fr = ctk.CTkFrame(bot, fg_color="transparent")
        fr.pack(fill="x", padx=10, pady=(0, 6))
        self.fps_var = tk.BooleanVar(value=bool(self.profiles_data.get("fps_boost", True)))
        ctk.CTkSwitch(fr, text="FPS Dostu", variable=self.fps_var, progress_color=MC_RED, command=self._save_toggles).pack(side="left")
        ctk.CTkButton(fr, text="Panel", width=56, height=24, fg_color=CARD_BG, command=self.open_fps_mods_panel).pack(side="right")

        self.fullscreen_var = tk.BooleanVar(value=bool(self.profiles_data.get("fullscreen", False)))
        ctk.CTkSwitch(bot, text="Tam Ekran", variable=self.fullscreen_var, progress_color=MC_RED, command=self._save_toggles).pack(anchor="w", padx=10, pady=(0, 8))

        main = ctk.CTkFrame(self, fg_color=BG_DARK)
        main.grid(row=0, column=1, sticky="nsew", padx=(0, 12), pady=12)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)

        nav = ctk.CTkFrame(main, fg_color=SIDEBAR_BG, height=46)
        nav.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        nav.grid_propagate(False)
        tabs = ["Oyna", "Modlar", "Skin & Kozmetik", "Xsmp Chat", "XSP & Gorev", "Doku Paketi", "Shader"]
        for t in tabs:
            b = ctk.CTkButton(nav, text=t, height=32, fg_color=MC_RED if t == "Oyna" else CARD_BG, command=lambda n=t: self.switch_main_tab(n))
            b.pack(side="left", padx=4, pady=7)
            self.top_tab_buttons[t] = b

        self.fabric_var = tk.BooleanVar(value=True)
        ctk.CTkSwitch(nav, text="Fabric", variable=self.fabric_var, progress_color=MC_RED, command=self._save_toggles).pack(side="right", padx=12)

        pc = ctk.CTkFrame(main, fg_color="transparent")
        pc.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        pc.grid_columnconfigure(0, weight=1)
        pc.grid_rowconfigure(0, weight=1)
        for t in tabs:
            p = ctk.CTkFrame(pc, fg_color=PANEL_BG)
            p.grid(row=0, column=0, sticky="nsew")
            self.tab_frames[t] = p

        self._build_play_page(self.tab_frames["Oyna"])
        self._build_mods_page(self.tab_frames["Modlar"])
        self._build_cosmetics_page(self.tab_frames["Skin & Kozmetik"])
        self._build_chat_page(self.tab_frames["Xsmp Chat"])
        self._build_xsp_tasks_page(self.tab_frames["XSP & Gorev"])
        self._build_rp_page(self.tab_frames["Doku Paketi"])
        self._build_shaders_page(self.tab_frames["Shader"])

        bar = ctk.CTkFrame(main, fg_color=SIDEBAR_BG, height=68)
        bar.grid(row=2, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.grid_columnconfigure(3, weight=1)

        cur_ver = str(self._get_instance().get("version", "26.2"))
        self.ver_btn = ctk.CTkButton(bar, text=f"{cur_ver} v", width=78, height=38, fg_color=CARD_BG, border_width=1, border_color=MC_RED, command=self.toggle_version_popup)
        self.ver_btn.grid(row=0, column=0, padx=(12, 6), pady=15)

        self.qver_262_btn = ctk.CTkButton(bar, text="26.2", width=52, height=34, fg_color=MC_RED if cur_ver == "26.2" else CARD_BG, command=lambda: self.select_instance("fabric-26.2"))
        self.qver_262_btn.grid(row=0, column=1, padx=(0, 4))
        self.qver_12111_btn = ctk.CTkButton(bar, text="1.21.11", width=62, height=34, fg_color=MC_RED if cur_ver == "1.21.11" else CARD_BG, command=lambda: self.select_instance("fabric-1.21.11"))
        self.qver_12111_btn.grid(row=0, column=2, padx=(0, 12))

        sc = ctk.CTkFrame(bar, fg_color="transparent")
        sc.grid(row=0, column=3, sticky="ew", padx=(0, 12))
        sc.grid_columnconfigure(0, weight=1)
        self.status_label = ctk.CTkLabel(sc, text="Oynamaya hazir.", anchor="w")
        self.status_label.grid(row=0, column=0, sticky="w")
        self.progress_bar = ctk.CTkProgressBar(sc, height=7, progress_color=MC_RED)
        self.progress_bar.set(0.06)
        self.progress_bar.grid(row=1, column=0, sticky="ew", pady=(4, 0))

        ctk.CTkButton(bar, text="Hesap Degistir", width=120, height=40, fg_color=CARD_BG, command=lambda: self.quick_switch_or_add_account(None)).grid(row=0, column=4, padx=(0, 8))
        self.play_btn = ctk.CTkButton(bar, text="OYNA", width=160, height=42, fg_color=MC_RED, hover_color=MC_RED_HOVER, font=ctk.CTkFont(size=16, weight="bold"), command=self.start_game)
        self.play_btn.grid(row=0, column=5, padx=(0, 12))

        self.switch_main_tab("Oyna")

    def switch_main_tab(self, tab_name: str):
        self.close_version_popup()
        self.tab_var.set(tab_name)
        for k, f in self.tab_frames.items():
            if k == tab_name:
                f.tkraise()
                self.top_tab_buttons[k].configure(fg_color=MC_RED)
            else:
                self.top_tab_buttons[k].configure(fg_color=CARD_BG)

    def refresh_profile_list(self):
        for w in self.profile_list_frame.winfo_children():
            w.destroy()
        act = self.get_active_username()
        for acc in self.profiles_data.get("accounts") or []:
            ctk.CTkButton(
                self.profile_list_frame,
                text=f"{'* ' if acc == act else ''}{acc}",
                anchor="w",
                fg_color=MC_RED if acc == act else CARD_BG,
                command=lambda u=acc: self.quick_switch_or_add_account(u),
            ).pack(fill="x", padx=6, pady=3)

    def _save_toggles(self):
        use_fabric = bool(self.fabric_var.get())
        fps_on = bool(self.fps_var.get())
        self._get_instance()["loader"] = "fabric" if use_fabric else "vanilla"
        self.profiles_data["use_fabric"] = use_fabric
        self.profiles_data["fps_boost"] = fps_on
        self.profiles_data["fullscreen"] = bool(self.fullscreen_var.get())
        self.save_profiles()
        if fps_on and use_fabric:
            self.install_selected_fps_mods_bg()

    def install_selected_fps_mods_bg(self):
        if hasattr(self, "fps_var") and not bool(self.fps_var.get()):
            return
        selected = [dict(m) for m in (self.profiles_data.get("fps_mods") or DEFAULT_FPS_MODS) if m.get("enabled")]
        if not selected:
            return

        def worker():
            if hasattr(self, "fps_var") and not bool(self.fps_var.get()):
                return
            for item in selected:
                slug = str(item.get("slug", "")).strip()
                if slug.lower() == "iris":
                    slug = "iris-shaders"
                hint = "0.9.2" if slug == "sodium" else str(item.get("version_hint", ""))
                self._download_modrinth_exact_sync(slug, str(item.get("title", "")), None, hint)

        threading.Thread(target=worker, daemon=True).start()
    def open_fps_mods_panel(self):
        win = ctk.CTkToplevel(self)
        win.title("FPS Dostu Mod Paneli")
        win.geometry("460x360")
        win.configure(fg_color=PANEL_BG)
        self.apply_xsmp_icon(win)
        fps_mods = self.profiles_data.setdefault("fps_mods", [dict(m) for m in DEFAULT_FPS_MODS])
        rows = []
        sc = ctk.CTkScrollableFrame(win, fg_color=SIDEBAR_BG)
        sc.pack(fill="both", expand=True, padx=12, pady=12)
        for m in fps_mods:
            r = ctk.CTkFrame(sc, fg_color=CARD_BG)
            r.pack(fill="x", pady=4)
            ev = tk.BooleanVar(value=bool(m.get("enabled", True)))
            ve = ctk.CTkEntry(r, width=110)
            ve.insert(0, "0.9.2" if m.get("slug") == "sodium" else str(m.get("version_hint", "")))
            ctk.CTkCheckBox(r, text=m.get("title", m.get("slug")), variable=ev, fg_color=MC_RED).pack(side="left", padx=8, pady=6)
            ve.pack(side="right", padx=8, pady=6)
            rows.append((m, ev, ve))

        def save():
            for m, ev, ve in rows:
                m["enabled"] = bool(ev.get())
                m["version_hint"] = ve.get().strip()
            self.save_profiles()
            win.destroy()
            self.install_selected_fps_mods_bg()

        ctk.CTkButton(win, text="Kaydet ve Yukle", fg_color="#166534", command=save).pack(pady=(0, 12))

    def _build_play_page(self, page):
        hero = ctk.CTkFrame(page, fg_color=HERO_BG, corner_radius=12, border_width=1, border_color=MC_RED)
        hero.pack(fill="both", expand=True, padx=12, pady=12)

        logo_card = ctk.CTkFrame(hero, fg_color=PANEL_BG, corner_radius=14, border_width=2, border_color=MC_RED)
        logo_card.pack(pady=(18, 10))
        if self.logo_hero_ctk is not None:
            ctk.CTkLabel(logo_card, image=self.logo_hero_ctk, text="").pack(padx=12, pady=12)
        elif self.logo_tk_hero is not None:
            tk.Label(logo_card, image=self.logo_tk_hero, bg=PANEL_BG, borderwidth=0, highlightthickness=0).pack(padx=12, pady=12)
        else:
            ctk.CTkLabel(logo_card, text="XSMP", font=ctk.CTkFont(size=36, weight="bold"), text_color=TEXT_MAIN).pack(padx=32, pady=24)

        inst = self._get_instance()
        self.active_inst_lbl = ctk.CTkLabel(hero, text=f"Aktif: {inst['name']} ({inst['version']})", font=ctk.CTkFont(size=15, weight="bold"))
        self.active_inst_lbl.pack(pady=(4, 4))
        self.hero_xsp_lbl = ctk.CTkLabel(hero, text=f"XSMP Parasi: {int(self.profiles_data.get('xsp', 100))} XSP", text_color="#4ade80")
        self.hero_xsp_lbl.pack(pady=(0, 8))
        self.instances_list_frame = ctk.CTkScrollableFrame(hero, fg_color=PANEL_BG, height=150)
        self.instances_list_frame.pack(fill="x", padx=28, pady=8)

    def _build_xsp_tasks_page(self, page):
        self.task_xsp_total_lbl = ctk.CTkLabel(page, text=f"Bakiye: {int(self.profiles_data.get('xsp', 100))} XSP", text_color="#4ade80")
        self.task_xsp_total_lbl.pack(anchor="w", padx=12, pady=8)
        self.tasks_list_frame = ctk.CTkScrollableFrame(page, fg_color=SIDEBAR_BG)
        self.tasks_list_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _build_mods_page(self, page):
        page.grid_columnconfigure(0, weight=3)
        page.grid_columnconfigure(1, weight=2)
        page.grid_rowconfigure(1, weight=1)
        inst = self._get_instance()
        top = ctk.CTkFrame(page, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=10)
        self.mod_ver_menu = ctk.CTkComboBox(top, values=self._get_version_choices(), width=96, command=self.on_mod_version_changed)
        self.mod_ver_menu.set(str(inst.get("version", "26.2")))
        self.mod_ver_menu.pack(side="left", padx=(0, 6))
        self.mod_loader_menu = ctk.CTkComboBox(top, values=["fabric", "forge", "neoforge", "quilt"], width=96, command=lambda _v: self.search_modrinth_mods())
        self.mod_loader_menu.set(str(inst.get("loader", "fabric")))
        self.mod_loader_menu.pack(side="left", padx=(0, 6))
        self.modrinth_search_entry = ctk.CTkEntry(top, placeholder_text="Mod ara...")
        self.modrinth_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(top, text="Ara", width=56, fg_color=MC_RED, command=self.search_modrinth_mods).pack(side="left", padx=(0, 4))
        ctk.CTkButton(top, text="FPS Panel", width=84, fg_color="#166534", command=self.open_fps_mods_panel).pack(side="left", padx=(0, 4))
        ctk.CTkButton(top, text="+ .jar", width=62, fg_color=CARD_BG, command=self.add_mod_file).pack(side="left")

        left = ctk.CTkFrame(page, fg_color=SIDEBAR_BG)
        left.grid(row=1, column=0, sticky="nsew", padx=(12, 6), pady=(0, 12))
        self.modrinth_results_frame = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.modrinth_results_frame.pack(fill="both", expand=True, padx=6, pady=6)

        right = ctk.CTkFrame(page, fg_color=SIDEBAR_BG)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 12), pady=(0, 12))
        self.installed_mods_title = ctk.CTkLabel(right, text=f"MODLAR ({inst['name']})", font=ctk.CTkFont(size=12, weight="bold"))
        self.installed_mods_title.pack(anchor="w", padx=10, pady=(8, 4))
        self.mods_list = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.mods_list.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def on_mod_version_changed(self, ver: str):
        inst = self._get_instance()
        inst["version"] = str(ver)
        self.profiles_data["version"] = str(ver)
        self.save_profiles()
        self.ver_btn.configure(text=f"{ver} v")
        self._refresh_quick_ver_buttons()
        self.refresh_installed_mods()
        self.search_modrinth_mods()

    def search_modrinth_mods(self):
        q = self.modrinth_search_entry.get().strip() if hasattr(self, "modrinth_search_entry") else ""
        ver = str(self._get_instance().get("version", "26.2"))
        loader = self.mod_loader_menu.get().strip() if hasattr(self, "mod_loader_menu") else "fabric"

        def worker():
            try:
                facets = json.dumps([[f"versions:{ver}"], [f"categories:{loader}"], ["project_type:mod"]])
                url = "https://api.modrinth.com/v2/search?" + urllib.parse.urlencode({"query": q, "facets": facets, "limit": "15"})
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "XsmpLauncher/2.2"}), timeout=10) as r:
                    hits = (json.loads(r.read().decode("utf-8", errors="ignore")) or {}).get("hits") or []
                if not hits:
                    fb = json.dumps([[f"categories:{loader}"], ["project_type:mod"]])
                    furl = "https://api.modrinth.com/v2/search?" + urllib.parse.urlencode({"query": q, "facets": fb, "limit": "15"})
                    with urllib.request.urlopen(urllib.request.Request(furl, headers={"User-Agent": "XsmpLauncher/2.2"}), timeout=10) as fr:
                        hits = (json.loads(fr.read().decode("utf-8", errors="ignore")) or {}).get("hits") or []
                self.after(0, lambda h=hits: self._render_modrinth_results(h))
            except Exception as e:
                self.after(0, lambda err=str(e): self.set_status(f"Arama hatasi: {err}"))

        threading.Thread(target=worker, daemon=True).start()

    def _fetch_modrinth_version_objects(self, project_id: str, ver: str, loader: str):
        slug = "iris-shaders" if str(project_id).strip().lower() == "iris" else str(project_id).strip()
        url = (
            f"https://api.modrinth.com/v2/project/{urllib.parse.quote(slug)}/version"
            f'?loaders={urllib.parse.quote(json.dumps([loader]))}&game_versions={urllib.parse.quote(json.dumps([ver]))}'
        )
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "XsmpLauncher/2.2"}), timeout=12) as r:
                items = json.loads(r.read().decode("utf-8", errors="ignore")) or []
        except urllib.error.HTTPError:
            items = []
        if items:
            return items
        fb = f"https://api.modrinth.com/v2/project/{urllib.parse.quote(slug)}/version"
        with urllib.request.urlopen(urllib.request.Request(fb, headers={"User-Agent": "XsmpLauncher/2.2"}), timeout=12) as r:
            return json.loads(r.read().decode("utf-8", errors="ignore")) or []

    def _render_modrinth_results(self, hits: list):
        for w in self.modrinth_results_frame.winfo_children():
            w.destroy()
        loader = self.mod_loader_menu.get().strip() if hasattr(self, "mod_loader_menu") else "fabric"
        ver = str(self._get_instance().get("version", "26.2"))
        for item in hits:
            pid = item.get("project_id") or item.get("slug") or ""
            title = item.get("title") or pid
            card = ctk.CTkFrame(self.modrinth_results_frame, fg_color=CARD_BG)
            card.pack(fill="x", pady=3, padx=2)
            ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=10, pady=8)
            ver_var = tk.StringVar(value="Surum Sec")
            ver_map = {}
            menu = ctk.CTkOptionMenu(card, values=["Yukleniyor..."], variable=ver_var, width=150)

            def load_v(p=pid, m=menu, vv=ver_var, vm=ver_map):
                def _bg():
                    try:
                        vl = self._fetch_modrinth_version_objects(p, ver, loader)
                        lbls = []
                        for v in vl[:20]:
                            lbl = f"{v.get('version_number')} ({', '.join(v.get('game_versions') or [])})"
                            vm[lbl] = str(v.get("id"))
                            lbls.append(lbl)
                        if lbls:
                            self.after(0, lambda: (m.configure(values=lbls), vv.set(lbls[0])))
                    except Exception:
                        pass
                threading.Thread(target=_bg, daemon=True).start()

            load_v()

            # Once surum secici, arkasindan Indir butonu[cite: 6]
            ctk.CTkButton(
                card,
                text="Indir",
                width=64,
                fg_color=MC_RED,
                command=lambda p=pid, t=title, vv=ver_var, vm=ver_map: self.download_modrinth_exact_version(p, t, vm.get(vv.get()), vv.get()),
            ).pack(side="right", padx=6)
            menu.pack(side="right", padx=4)

    def _download_modrinth_exact_sync(self, project_id: str, title: str, version_id: str | None = None, version_label: str = ""):
        inst = self._get_instance()
        ver = str(inst.get("version", "26.2"))
        loader = self.mod_loader_menu.get().strip() if hasattr(self, "mod_loader_menu") else "fabric"
        target_dir = self._get_instance_mods_dir(inst["id"])
        os.makedirs(target_dir, exist_ok=True)
        slug = "iris-shaders" if str(project_id).strip().lower() == "iris" else str(project_id).strip()
        self.after(0, lambda: self.set_status(f"Indiriliyor: {title}..."))
        try:
            versions = self._fetch_modrinth_version_objects(slug, ver, loader)
            if not versions:
                self.after(0, lambda: self.set_status(f"{title} icin surum bulunamadi."))
                return
            chosen = next((v for v in versions if version_id and str(v.get("id")) == str(version_id)), None)
            if not chosen and version_label:
                hint = version_label.split(" (", 1)[0].strip().lower()
                chosen = next((v for v in versions if _matches_version_hint(str(v.get("version_number", "")), hint)), None)
            if not chosen:
                chosen = versions[0]
            files = chosen.get("files") or []
            primary = next((f for f in files if f.get("primary")), files[0] if files else None)
            v_num = str(chosen.get("version_number", ""))
            filename = (primary.get("filename") if primary else None) or f"{slug}-{v_num}.jar"
            if not filename.lower().endswith(".jar"): filename += ".jar"
            dst_path = os.path.join(target_dir, filename)
            cands = []
            for fobj in files:
                cands.extend(_build_modrinth_url_candidates(fobj, slug, str(chosen.get("id") or ""), filename))
            ok = False
            last_err = None
            for u in cands:
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": "XsmpLauncher/2.2"})
                    with urllib.request.urlopen(req, timeout=30) as resp, open(dst_path, "wb") as out:
                        shutil.copyfileobj(resp, out)
                    ok = True
                    break
                except Exception as e:
                    last_err = e
            if not ok:
                raise last_err or RuntimeError("Indirme basarisiz.")
            if not zipfile.is_zipfile(dst_path) or os.path.getsize(dst_path) < 512:
                try: os.remove(dst_path)
                except Exception: pass
                raise RuntimeError("Inen .jar bozuk.")
            self.after(0, lambda fn=filename, vn=v_num: (self.refresh_instances_ui(), self.refresh_installed_mods(), self.complete_task_by_id("t2"), self.set_status(f"Kuruldu: {fn} ({vn})")))
        except Exception as e:
            log_fatal(traceback.format_exc())
            self.after(0, lambda err=str(e): self.set_status(f"Indirme hatasi: {err}"))
    def download_modrinth_exact_version(self, project_id: str, title: str, version_id: str | None = None, version_label: str = ""):
        threading.Thread(target=self._download_modrinth_exact_sync, args=(project_id, title, version_id, version_label), daemon=True).start()

    def add_mod_file(self):
        inst = self._get_instance()
        files = filedialog.askopenfilenames(filetypes=[("JAR Mod", "*.jar")])
        tdir = self._get_instance_mods_dir(inst["id"])
        for f in files or []:
            if os.path.exists(f) and zipfile.is_zipfile(f):
                shutil.copy2(f, os.path.join(tdir, os.path.basename(f)))
        self.refresh_installed_mods()

    def delete_installed_mod(self, filename: str):
        inst = self._get_instance()
        tdir = self._get_instance_mods_dir(inst["id"])
        target = os.path.join(tdir, os.path.basename(filename))
        if os.path.isfile(target):
            os.remove(target)
        disabled = inst.get("disabled_mods") or []
        if filename in disabled:
            inst["disabled_mods"] = [x for x in disabled if x != filename]
            self.save_profiles()
        self.refresh_installed_mods()
        self.refresh_instances_ui()
        self.set_status(f"Silindi: {filename}")

    def refresh_installed_mods(self):
        inst = self._get_instance()
        if hasattr(self, "installed_mods_title"):
            self.installed_mods_title.configure(text=f"MODLAR ({inst['name']})")
        for w in self.mods_list.winfo_children():
            w.destroy()
        tdir = self._get_instance_mods_dir(inst["id"])
        for fn in sorted(f for f in os.listdir(tdir) if f.endswith(".jar")):
            r = ctk.CTkFrame(self.mods_list, fg_color=CARD_BG)
            r.pack(fill="x", pady=2, padx=4)
            ctk.CTkLabel(r, text=fn, font=ctk.CTkFont(size=11)).pack(side="left", padx=8, pady=5, fill="x", expand=True)
            ctk.CTkButton(r, text="Sil", width=48, height=24, fg_color="#7f1d1d", hover_color=MC_RED, command=lambda k=fn: self.delete_installed_mod(k)).pack(side="right", padx=6, pady=4)
    def _build_rp_page(self, page):
        ctk.CTkButton(page, text="Zorunlu TexturePack Download", fg_color=MC_RED, command=self.download_required_texturepack).pack(anchor="w", padx=12, pady=12)
        self.rp_list = ctk.CTkScrollableFrame(page, fg_color=SIDEBAR_BG)
        self.rp_list.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def set_mandatory_texturepack(self, pack_name: str):
        inst = self._get_instance()
        inst["required_texturepack"] = pack_name
        self.profiles_data["required_texturepack"] = pack_name
        self.save_profiles()
        self._apply_mandatory_texturepack_to_options(pack_name)
        self.refresh_resourcepacks_ui()

    def refresh_resourcepacks_ui(self):
        for w in self.rp_list.winfo_children():
            w.destroy()
        for fn in self._available_texturepacks():
            ctk.CTkLabel(self.rp_list, text=fn).pack(anchor="w", padx=10, pady=4)

    def _build_shaders_page(self, page):
        self.shaders_list = ctk.CTkScrollableFrame(page, fg_color=SIDEBAR_BG)
        self.shaders_list.pack(fill="both", expand=True, padx=12, pady=12)

    def refresh_shaders_ui(self):
        for w in self.shaders_list.winfo_children():
            w.destroy()
        for fn in sorted(os.listdir(self._get_instance_shader_dir())):
            ctk.CTkLabel(self.shaders_list, text=fn).pack(anchor="w", padx=10, pady=3)

    def _build_cosmetics_page(self, page):
        ctk.CTkButton(page, text="PNG Skin Sec", fg_color=MC_RED, command=self.choose_skin).pack(anchor="w", padx=12, pady=12)
        self.skin_preview_lbl = ctk.CTkLabel(page, text="Skin Yok")
        self.skin_preview_lbl.pack(anchor="w", padx=12)

    def refresh_skin_preview(self):
        pass

    def choose_skin(self):
        p = filedialog.askopenfilename(filetypes=[("PNG Skin", "*.png")])
        if p and os.path.exists(p):
            dst = os.path.join(SKINS_DIR, "skin.png")
            shutil.copy2(p, dst)
            self.profiles_data["skin_path"] = dst
            self.save_profiles()

    def _build_chat_page(self, page):
        self.friends_panel = ctk.CTkFrame(page, width=160, fg_color=SIDEBAR_BG)
        self.friends_panel.pack(side="left", fill="y", padx=12, pady=12)
        self.chat_box = ctk.CTkTextbox(page, fg_color=BG_DARK)
        self.chat_box.pack(fill="both", expand=True, padx=(0, 12), pady=12)

    def refresh_friends_ui(self):
        pass

    def refresh_chat_ui(self):
        pass

    def on_ram_changed(self, val):
        gb = int(val)
        self.ram_lbl.configure(text=f"RAM: {gb} GB")
        self.profiles_data["ram_gb"] = gb
        self.save_profiles()

    def _open_dir(self, path: str):
        os.makedirs(path, exist_ok=True)
        if os.name == "nt":
            os.startfile(path)
        elif sys.platform == "darwin":
            try:
                subprocess.Popen(["open", path])
            except Exception:
                pass
        elif sys.platform.startswith("linux"):
            try:
                subprocess.Popen(["xdg-open", path])
            except Exception:
                pass

    def start_game(self):
        if self.is_launching:
            return
        req = self._get_required_texturepack()
        if not req:
            self.set_status("Zorunlu TexturePack gerekli!")
            self.switch_main_tab("Doku Paketi")
            return
        user = self.get_active_username()
        if not self.verify_account_password_if_needed(user):
            return
        inst = dict(self._get_instance())
        self.is_launching = True
        self.play_btn.configure(state="disabled", text="BASLATILIYOR...")
        threading.Thread(target=self._launch_worker, args=(user, inst, req), daemon=True).start()

    def _launch_worker(self, user: str, inst: dict, req_pack: str):
        try:
            inst_id = str(inst["id"])
            inst_dir = self._get_instance_dir(inst_id)
            _xsmp_write_servers_dat(inst_dir)
            mods_dir = self._get_instance_mods_dir(inst_id)
            self._apply_mandatory_texturepack_to_options(req_pack)

            disabled = set(inst.get("disabled_mods") or [])
            launch_mods = os.path.join(inst_dir, "_active_mods")
            shutil.rmtree(launch_mods, ignore_errors=True)
            os.makedirs(launch_mods, exist_ok=True)
            _xsmp_purge_sodium_094([mods_dir, launch_mods, MC_DIR])
            for fn in os.listdir(mods_dir):
                src = os.path.join(mods_dir, fn)
                if os.path.isfile(src) and fn.endswith(".jar") and zipfile.is_zipfile(src) and fn not in disabled:
                    shutil.copy2(src, os.path.join(launch_mods, fn))

            cb = {"setStatus": lambda t: self.after(0, lambda s=t: self.set_status(s)), "setProgress": lambda _v: None, "setMax": lambda _v: None}
            ram_mb = int(self.profiles_data.get("ram_gb", 10)) * 1024
            opts = {
                "username": user,
                "uuid": str(uuid.uuid3(uuid.NAMESPACE_DNS, f"OfflinePlayer:{user}")),
                "token": "0",
                "gameDirectory": inst_dir,
                "jvmArguments": [f"-Xmx{ram_mb}M", f"-Xms{max(1024, ram_mb // 2)}M"],
            }
            ver = str(inst.get("version") or "26.2")
            minecraft_launcher_lib.install.install_minecraft_version(ver, MC_DIR, callback=cb)
            launch_id = ver
            if str(inst.get("loader") or "fabric").lower() == "fabric":
                try:
                    minecraft_launcher_lib.fabric.install_fabric(ver, MC_DIR, callback=cb)
                    for entry in os.listdir(os.path.join(MC_DIR, "versions")):
                        if entry.startswith("fabric-loader-") and entry.endswith(f"-{ver}"):
                            launch_id = entry
                            break
                except Exception:
                    pass
            cmd = minecraft_launcher_lib.command.get_minecraft_command(launch_id, MC_DIR, opts)
            if str(inst.get("loader") or "fabric").lower() == "fabric":
                cmd = [cmd[0], f"-Dfabric.modsFolder={launch_mods}"] + cmd[1:]
            subprocess.Popen(cmd, cwd=inst_dir)
            self.after(0, lambda: (self.complete_task_by_id("t1"), self.set_status(f"{inst['name']} baslatildi.")))
        except Exception as e:
            log_fatal(traceback.format_exc())
            self.after(0, lambda err=str(e): self.set_status(f"Hata: {err}"))
        finally:
            self.is_launching = False
            self.after(0, lambda: self.play_btn.configure(state="normal", text="OYNA"))


def _xsmp_write_servers_dat(g):
    import struct

    def st(k, v):
        kb, vb = k.encode("utf-8"), v.encode("utf-8")
        return b"\x08" + struct.pack(">H", len(kb)) + kb + struct.pack(">H", len(vb)) + vb

    def bt(k, v):
        kb = k.encode("utf-8")
        return b"\x01" + struct.pack(">H", len(kb)) + kb + struct.pack(">B", 1 if v else 0)

    e = b"\x0a" + st("name", "Xsmp") + st("ip", "governors-hydrocodone.tun.ply.gg") + bt("acceptTextures", True) + b"\x00"
    sv = b"\x09" + struct.pack(">H", 7) + b"servers" + b"\x0a" + struct.pack(">I", 1) + e
    rt = b"\x0a" + struct.pack(">H", 0) + sv + b"\x00"
    for d in (g, MC_DIR):
        if d:
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "servers.dat"), "wb") as f:
                f.write(rt)


if __name__ == "__main__":
    try:
        app = XsmpLauncherApp()
        app.mainloop()
    except Exception:
        log_fatal(traceback.format_exc())
        raise
