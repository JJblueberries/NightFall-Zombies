#!/usr/bin/env python3
"""
Nightfall: iOS project setup.
Run after `npx cap add ios --packagemanager CocoaPods` (and again after `npx cap sync ios` is harmless).
Applies every Xcode setting from SETUP.md automatically:
  - Info.plist: AdMob App ID, tracking-permission text, SKAdNetwork IDs
  - Game Center entitlement file + wiring it into the Xcode build settings
  - Build number (from the BUILD_NUMBER environment variable, e.g. on Codemagic)
In-App Purchase needs no entitlement; it only has to be enabled on the App ID in Apple's developer portal.
"""
import os, plistlib, re, sys

# Nightfall AdMob App ID (the one with "~")
ADMOB_APP_ID = "ca-app-pub-6626731542445511~1713331362"
# App Store version shown to players. Raise it for every update (1.0.1, 1.0.2, 1.1 ...).
APP_VERSION = "1.1.0"
TRACKING_TEXT = "This lets us show you more relevant ads and keeps Nightfall free."
# Google's own network ID. For higher ad revenue later, add the rest of Google's list:
# https://developers.google.com/admob/ios/quick-start  ("Update your Info.plist")
SKADNETWORK_IDS = ["cstr6suwn9.skadnetwork"]

ROOT = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(ROOT, "ios", "App", "App")
PLIST = os.path.join(APP_DIR, "Info.plist")
ENT = os.path.join(APP_DIR, "App.entitlements")
PBX = os.path.join(ROOT, "ios", "App", "App.xcodeproj", "project.pbxproj")

def fail(msg):
    print("ERROR: " + msg); sys.exit(1)

for p in (PLIST, PBX):
    if not os.path.exists(p):
        fail(p + " not found. Run `npx cap add ios --packagemanager CocoaPods` first.")

# 1) Info.plist
with open(PLIST, "rb") as f:
    info = plistlib.load(f)
info["GADApplicationIdentifier"] = ADMOB_APP_ID
info["NSUserTrackingUsageDescription"] = TRACKING_TEXT
existing = {d.get("SKAdNetworkIdentifier") for d in info.get("SKAdNetworkItems", [])}
items = info.get("SKAdNetworkItems", [])
for sid in SKADNETWORK_IDS:
    if sid not in existing:
        items.append({"SKAdNetworkIdentifier": sid})
info["SKAdNetworkItems"] = items
info["ITSAppUsesNonExemptEncryption"] = False  # skips the export-compliance question on every upload
info["UISupportedInterfaceOrientations"] = ["UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]   # iPhone: landscape only (first-person shooter)
info["UISupportedInterfaceOrientations~ipad"] = ["UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]
info["UIRequiresFullScreen"] = True  # needed for landscape-only on iPad
with open(PLIST, "wb") as f:
    plistlib.dump(info, f)
print("Info.plist updated")
if ADMOB_APP_ID.startswith("ca-app-pub-3940256099942544"):
    print("WARNING: using Google's TEST AdMob App ID. Paste your real Nightfall App ID into ios_setup.py before the App Store build.")

# 2) Game Center entitlement
with open(ENT, "wb") as f:
    plistlib.dump({"com.apple.developer.game-center": True}, f)
print("App.entitlements written (Game Center)")

# 3) Build settings: entitlements file + optional build number
pbx = open(PBX, encoding="utf-8").read()
def patch_block(m):
    block = m.group(0)
    if "PRODUCT_BUNDLE_IDENTIFIER" not in block:
        return block
    if "CODE_SIGN_ENTITLEMENTS" not in block:
        block = block.replace("buildSettings = {", "buildSettings = {\n\t\t\t\tCODE_SIGN_ENTITLEMENTS = App/App.entitlements;", 1)
    block = re.sub(r"MARKETING_VERSION = [^;]+;", "MARKETING_VERSION = %s;" % APP_VERSION, block)
    bn = os.environ.get("BUILD_NUMBER")
    if bn and bn.isdigit():
        block = re.sub(r"CURRENT_PROJECT_VERSION = [^;]+;", "CURRENT_PROJECT_VERSION = %s;" % bn, block)
    return block
new = re.sub(r"buildSettings = \{.*?\n\t\t\t\};", patch_block, pbx, flags=re.S)
if new.count("CODE_SIGN_ENTITLEMENTS = App/App.entitlements;") < 2:
    fail("could not add the entitlements setting to both Debug and Release builds")
open(PBX, "w", encoding="utf-8").write(new)
print("App version " + APP_VERSION)
print("Xcode build settings updated" + (" (build number %s)" % os.environ["BUILD_NUMBER"] if os.environ.get("BUILD_NUMBER", "").isdigit() else ""))

# 4) App icon + launch (splash) screen, replacing Capacitor's placeholders
import shutil
RES = os.path.join(ROOT, "resources")
ASSETS = os.path.join(APP_DIR, "Assets.xcassets")
icon_src = os.path.join(RES, "AppIcon-1024.png")
splash_src = os.path.join(RES, "splash-2732.png")
if os.path.exists(icon_src):
    shutil.copyfile(icon_src, os.path.join(ASSETS, "AppIcon.appiconset", "AppIcon-512@2x.png"))
    print("App icon installed")
else:
    print("WARNING: resources/AppIcon-1024.png missing; the app will use the placeholder icon")
if os.path.exists(splash_src):
    for name in ("splash-2732x2732.png", "splash-2732x2732-1.png", "splash-2732x2732-2.png"):
        shutil.copyfile(splash_src, os.path.join(ASSETS, "Splash.imageset", name))
    print("Launch screen installed")
print("Done.")
