"""Build a private, re-signable iPhone archive using the upstream fixture profiles."""
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import sys
import zipfile


def credentials():
    api_id = os.getenv("TG_API_ID", "")
    api_hash = os.getenv("TG_API_HASH", "")
    if not api_id and not api_hash:
        print("Private testing only: using the configuration included in Telegram-iOS")
        return None, None
    if not re.fullmatch(r"[1-9][0-9]{0,9}", api_id) or int(api_id) > 2147483647:
        raise SystemExit("Set TG_API_ID in repository Actions secrets")
    if not re.fullmatch(r"[a-fA-F0-9]{32}", api_hash):
        raise SystemExit("Set TG_API_HASH in repository Actions secrets")
    return api_id, api_hash


def configure():
    api_id, api_hash = credentials()
    root = Path("ios")
    # For unsigned archives rules_apple still tries to embed a missing
    # provisioning profile. Omit only that packaging step for ios_application.
    rules = root / "build-system/bazel-rules/rules_apple/apple/internal/ios_rules.bzl"
    code = rules.read_text()
    block = "if platform_prerequisites.platform.is_device:\n        processor_partials.append(\n            partials.provisioning_profile_partial("
    if block not in code:
        raise RuntimeError("Review updated rules_apple packaging")
    rules.write_text(code.replace(block, block.replace("is_device:", "is_device and provisioning_profile:"), 1))
    # The downloadable artifact does not include dSYMs. Avoid generating
    # their debug information during this constrained private build.
    make = root / "build-system/Make/Make.py"
    source = make.read_text()
    source = source.replace("'--apple_generate_dsym',", "").replace("'--output_groups=+dsyms',", "")
    make.write_text(source)
    # Keep only identifiers required by Telegram's fixture profiles.
    fixture = json.loads((root / "build-system/appstore-configuration.json").read_text())
    config = json.loads((root / "build-system/template_minimal_development_configuration.json").read_text())
    config.update(bundle_id=fixture["bundle_id"], team_id=fixture["team_id"],
                  api_id=api_id or fixture["api_id"], api_hash=api_hash or fixture["api_hash"], is_internal_build="false",
                  is_appstore_build="false", enable_icloud=False, enable_siri=False,
                  app_specific_url_scheme="opengram")
    os.umask(0o077)
    with (Path(os.environ["RUNNER_TEMP"]) / "opengram.json").open("x") as output:
        json.dump(config, output)
    with (root / ".bazelrc").open("a") as output:
        output.write("\nbuild --//Telegram:disableExtensions\nbuild --//Telegram:disableProvisioningProfiles\nbuild --features=disable_legacy_signing\nbuild --jobs=3\n")


def package(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as ipa:
        plists = [n for n in ipa.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
        if len(plists) != 1:
            raise ValueError("Expected one iPhone application")
        plist = plists[0]
        root = plist.removesuffix("Info.plist")
        info = plistlib.loads(ipa.read(plist))
        if "iPhoneOS" not in info.get("CFBundleSupportedPlatforms", []):
            raise ValueError("Not a device build")
        if not ipa.getinfo(root + info["CFBundleExecutable"]).file_size:
            raise ValueError("Empty executable")
        info.update(CFBundleIdentifier="org.opengram.ios", CFBundleDisplayName="Opengram",
                    CFBundleName="Opengram")
        # Sideloadly supplies the real provisioning profile and signs the modified bundle.
        with zipfile.ZipFile(dest, "w") as out:
            for entry in ipa.infolist():
                name = entry.filename
                if not name.startswith(root):
                    continue
                relative = name[len(root):]
                if relative.startswith(("PlugIns/", "Watch/", "_CodeSignature/")) or relative == "embedded.mobileprovision":
                    continue
                if name == plist:
                    out.writestr(entry, plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
                else:
                    with ipa.open(entry) as src, out.open(entry, "w") as dst:
                        shutil.copyfileobj(src, dst, 1024 * 1024)
    with zipfile.ZipFile(dest) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt output IPA")
    digest = hashlib.sha256()
    with dest.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    print("Opengram.ipa SHA-256", digest.hexdigest())


if __name__ == "__main__":
    if sys.argv[1:] == ["validate"]:
        credentials()
    elif sys.argv[1:] == ["configure"]:
        configure()
    elif sys.argv[1:] == ["package"]:
        package(Path("ios/bazel-bin/Telegram/Telegram.ipa"), Path("dist/Opengram.ipa"))
    else:
        raise SystemExit("Use validate, configure or package")
