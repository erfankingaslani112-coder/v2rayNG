#!/usr/bin/env python3
"""
EA VPN Automated Rebrand & V2Box-Style Navy UI Patcher for v2rayNG.
Preserves 100% of v2rayNG core & ViewBinding IDs so compilation never breaks.
"""

import os
import re
import glob
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

APP_NAME = "EA VPN"
APP_ID = "com.eavpn.android"

# EA VPN Navy Palette
NAVY_BG = "#0B132B"
NAVY_SURFACE = "#16213E"
NAVY_BORDER = "#233554"
ACCENT_BLUE = "#3B82F6"
CONNECTED_GREEN = "#10B981"
TEXT_PRIMARY = "#FFFFFF"
TEXT_SECONDARY = "#94A3B8"


def find_app_dir() -> Path:
    candidates = [
        Path("V2rayNG/app"),
        Path("app"),
    ]
    for c in candidates:
        if (c / "src/main/AndroidManifest.xml").exists():
            return c
    raise FileNotFoundError("Could not find V2rayNG/app directory.")


def patch_gradle(app_dir: Path):
    for name in ("build.gradle.kts", "build.gradle"):
        gradle_file = app_dir / name
        if not gradle_file.exists():
            continue
        content = gradle_file.read_text(encoding="utf-8")
        # Replace applicationId only (keep namespace intact!)
        new_content = re.sub(
            r'(applicationId\s*=?\s*)"[^"]+"',
            rf'\1"{APP_ID}"',
            content,
        )
        # Ensure output APK name contains EA-VPN if set
        new_content = new_content.replace("v2rayNG", "EA-VPN")
        gradle_file.write_text(new_content, encoding="utf-8")
        print(f"[OK] Patched {gradle_file} -> applicationId = {APP_ID}")


def patch_strings(res_dir: Path):
    count = 0
    for xml_path in res_dir.glob("values*/strings.xml"):
        text = xml_path.read_text(encoding="utf-8")
        new_text = re.sub(
            r'(<string\s+name="app_name"[^>]*>)[^<]*(</string>)',
            rf'\1{APP_NAME}\2',
            text,
        )
        if new_text != text:
            xml_path.write_text(new_text, encoding="utf-8")
            count += 1
    print(f"[OK] Updated app_name to '{APP_NAME}' in {count} strings.xml files.")


def install_drawables(res_dir: Path):
    drawable_dir = res_dir / "drawable"
    drawable_dir.mkdir(parents=True, exist_ok=True)

    card_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="{NAVY_SURFACE}" />
    <stroke android:width="1dp" android:color="{NAVY_BORDER}" />
    <corners android:radius="16dp" />
</shape>
"""
    (drawable_dir / "bg_eavpn_card.xml").write_text(card_xml, encoding="utf-8")

    pill_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="{NAVY_SURFACE}" />
    <stroke android:width="1dp" android:color="{NAVY_BORDER}" />
    <corners android:radius="24dp" />
</shape>
"""
    (drawable_dir / "bg_eavpn_pill.xml").write_text(pill_xml, encoding="utf-8")
    print("[OK] Installed EA VPN rounded navy card & pill drawables.")


def install_colors_and_theme(res_dir: Path):
    values_dir = res_dir / "values"
    values_night_dir = res_dir / "values-night"
    values_dir.mkdir(parents=True, exist_ok=True)
    values_night_dir.mkdir(parents=True, exist_ok=True)

    ea_colors_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ea_navy_bg">{NAVY_BG}</color>
    <color name="ea_navy_surface">{NAVY_SURFACE}</color>
    <color name="ea_navy_border">{NAVY_BORDER}</color>
    <color name="ea_accent_blue">{ACCENT_BLUE}</color>
    <color name="ea_connected_green">{CONNECTED_GREEN}</color>
    <color name="ea_text_primary">{TEXT_PRIMARY}</color>
    <color name="ea_text_secondary">{TEXT_SECONDARY}</color>
</resources>
"""
    (values_dir / "colors_eavpn.xml").write_text(ea_colors_xml, encoding="utf-8")

    # Override standard v2rayNG color tokens safely in both values & values-night
    color_overrides = {
        "colorPrimary": NAVY_BG,
        "colorPrimaryDark": NAVY_BG,
        "colorAccent": ACCENT_BLUE,
        "color_fab_active": CONNECTED_GREEN,
        "color_fab_inactive": ACCENT_BLUE,
        "colorSelected": NAVY_SURFACE,
        "colorBackground": NAVY_BG,
        "colorSurface": NAVY_SURFACE,
        "colorPing": CONNECTED_GREEN,
        "colorPingRed": "#EF4444",
    }

    for folder in (values_dir, values_night_dir):
        colors_file = folder / "colors.xml"
        if not colors_file.exists():
            continue
        text = colors_file.read_text(encoding="utf-8")
        for key, val in color_overrides.items():
            text = re.sub(
                rf'(<color\s+name="{key}"[^>]*>)[^<]*(</color>)',
                rf'\1{val}\2',
                text,
            )
        colors_file.write_text(text, encoding="utf-8")

    # Patch themes.xml / styles.xml to enforce Navy status bar, nav bar, and background
    for folder in (values_dir, values_night_dir):
        for theme_name in ("themes.xml", "styles.xml"):
            tf = folder / theme_name
            if not tf.exists():
                continue
            text = tf.read_text(encoding="utf-8")
            # Force dark navy windowBackground & bars inside AppTheme / AppTheme.NoActionBar
            inject_items = f"""
        <item name="android:windowBackground">{NAVY_BG}</item>
        <item name="android:statusBarColor">{NAVY_BG}</item>
        <item name="android:navigationBarColor">{NAVY_SURFACE}</item>
        <item name="colorSurface">{NAVY_SURFACE}</item>
        <item name="colorPrimary">{ACCENT_BLUE}</item>"""

            # Only inject if not already injected
            if "ea_injected" not in text:
                text = re.sub(
                    r'(<style\s+name="AppTheme[^"]*"[^/>]*>)',
                    rf'\1<!-- ea_injected -->{inject_items}',
                    text,
                )
                tf.write_text(text, encoding="utf-8")
    print("[OK] Applied EA VPN Navy theme & colors.")


def install_logo(res_dir: Path):
    logo_src = Path("eavpn/eavpn_logo.png")
    if not logo_src.exists():
        print("[WARN] eavpn/eavpn_logo.png not found; skipping icon replacement.")
        return
    if Image is None:
        print("[WARN] Pillow not installed; skipping icon resize.")
        return

    img = Image.open(logo_src).convert("RGBA")

    # Save nodpi foreground drawable for adaptive icons
    nodpi = res_dir / "drawable-nodpi"
    nodpi.mkdir(parents=True, exist_ok=True)
    img.resize((512, 512), Image.LANCZOS).save(nodpi / "ic_eavpn_logo.png", "PNG")

    # Replace legacy mipmap icons
    densities = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    for folder_name, px in densities.items():
        d = res_dir / folder_name
        if not d.exists():
            d.mkdir(parents=True, exist_ok=True)
        # Remove old webp/png launcher icons to avoid duplicate resource conflicts
        for old in list(d.glob("ic_launcher*.webp")) + list(d.glob("ic_launcher*.png")):
            old.unlink()
        resized = img.resize((px, px), Image.LANCZOS)
        resized.save(d / "ic_launcher.png", "PNG")
        resized.save(d / "ic_launcher_round.png", "PNG")
        resized.save(d / "ic_launcher_foreground.png", "PNG")

    # Update Adaptive Icons (Android 8+)
    anydpi = res_dir / "mipmap-anydpi-v26"
    anydpi.mkdir(parents=True, exist_ok=True)
    adaptive_xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ea_navy_bg" />
    <foreground android:drawable="@drawable/ic_eavpn_logo" />
</adaptive-icon>
"""
    (anydpi / "ic_launcher.xml").write_text(adaptive_xml, encoding="utf-8")
    (anydpi / "ic_launcher_round.xml").write_text(adaptive_xml, encoding="utf-8")
    print("[OK] Installed EA VPN launcher icons across all densities + adaptive icons.")


def restyle_layouts(res_dir: Path):
    """
    Safely restyles activity_main.xml and item_recycler_main.xml into a clean
    V2Box-inspired Navy UI while keeping every existing view ID intact.
    """
    NS_ANDROID = "{http://schemas.android.com/apk/res/android}"
    NS_APP = "{http://schemas.android.com/apk/res-auto}"
    ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
    ET.register_namespace("app", "http://schemas.android.com/apk/res-auto")
    ET.register_namespace("tools", "http://schemas.android.com/tools")

    # 1. Restyle activity_main.xml
    main_xml = res_dir / "layout/activity_main.xml"
    if main_xml.exists():
        tree = ET.parse(main_xml)
        root = tree.getroot()
        root.set(f"{NS_ANDROID}background", "@color/ea_navy_bg")

        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            elem_id = elem.get(f"{NS_ANDROID}id", "")

            if "toolbar" in elem_id.lower() or tag.endswith("Toolbar"):
                elem.set(f"{NS_ANDROID}background", "@color/ea_navy_bg")
                elem.set(f"{NS_APP}title", APP_NAME)
                elem.set(f"{NS_APP}titleTextColor", "@color/ea_text_primary")

            elif "fab" in elem_id.lower() or tag.endswith("FloatingActionButton"):
                # V2Box-style prominent centered connect button
                elem.set(f"{NS_ANDROID}layout_gravity", "bottom|center_horizontal")
                elem.set(f"{NS_ANDROID}layout_marginBottom", "72dp")
                elem.set(f"{NS_APP}fabCustomSize", "76dp")
                elem.set(f"{NS_APP}maxImageSize", "36dp")
                elem.set(f"{NS_APP}elevation", "10dp")
                elem.set(f"{NS_APP}tint", "@color/ea_text_primary")

            elif "layout_test" in elem_id.lower():
                elem.set(f"{NS_ANDROID}background", "@drawable/bg_eavpn_pill")
                elem.set(f"{NS_ANDROID}layout_margin", "12dp")
                elem.set(f"{NS_ANDROID}padding", "10dp")

            elif "tv_test_state" in elem_id.lower():
                elem.set(f"{NS_ANDROID}textColor", "@color/ea_text_primary")

            elif "nav_view" in elem_id.lower() or tag.endswith("NavigationView"):
                elem.set(f"{NS_ANDROID}background", "@color/ea_navy_surface")

            elif "tab_group" in elem_id.lower() or tag.endswith("TabLayout"):
                elem.set(f"{NS_ANDROID}background", "@color/ea_navy_bg")
                elem.set(f"{NS_APP}tabTextColor", "@color/ea_text_secondary")
                elem.set(f"{NS_APP}tabSelectedTextColor", "@color/ea_text_primary")
                elem.set(f"{NS_APP}tabIndicatorColor", "@color/ea_accent_blue")

        tree.write(main_xml, encoding="utf-8", xml_declaration=True)
        print("[OK] Restyled activity_main.xml (V2Box-style Navy layout).")

    # 2. Restyle item_recycler_main.xml (server cards)
    item_xml = res_dir / "layout/item_recycler_main.xml"
    if item_xml.exists():
        tree = ET.parse(item_xml)
        root = tree.getroot()
        for elem in root.iter():
            elem_id = elem.get(f"{NS_ANDROID}id", "")
            if "info_container" in elem_id.lower() or "item_bg" in elem_id.lower():
                elem.set(f"{NS_ANDROID}background", "@drawable/bg_eavpn_card")
                elem.set(f"{NS_ANDROID}layout_marginHorizontal", "12dp")
                elem.set(f"{NS_ANDROID}layout_marginVertical", "6dp")
                elem.set(f"{NS_ANDROID}padding", "12dp")
        tree.write(item_xml, encoding="utf-8", xml_declaration=True)
        print("[OK] Restyled item_recycler_main.xml (Navy rounded server cards).")


def main():
    app_dir = find_app_dir()
    res_dir = app_dir / "src/main/res"
    print(f"Found v2rayNG app directory: {app_dir}")
    patch_gradle(app_dir)
    patch_strings(res_dir)
    install_drawables(res_dir)
    install_colors_and_theme(res_dir)
    install_logo(res_dir)
    restyle_layouts(res_dir)
    print("\n=== EA VPN Rebrand Completed Successfully ===")


if __name__ == "__main__":
    main()
