"""Run pure Swift portions of the actual patch without a Telegram session."""
from pathlib import Path
import subprocess
import tempfile

source = Path("submodules/TelegramCore/Sources/Opengram.swift").read_text()
def section(start, end):
    return source[source.index(start):source.index(end, source.index(start))]

program = """
import Foundation
struct PeerId {
    let value: Int64
    func toInt64() -> Int64 { value }
}
enum Opengram {
    enum Failure: Error { case unreadable }
    static let queue = DispatchQueue(label: "test")
    static var options: Set<String>?
    static func settings() throws -> Set<String> {
        guard let options = options else { throw Failure.unreadable }
        return options
    }
""" + section("public enum Option", "private static let queue") + section("public static func enabled", "public static func recording") + section("static func localWriteMode", "static func saveStatus") + section("public static func displayEvent", "static func eligible") + r"""
}
let a = PeerId(value: 11)
let b = PeerId(value: 12)
precondition(Opengram.localWriteMode(a) == nil)
precondition(Opengram.hideAds(for: a))
Opengram.options = []
precondition(Opengram.text("English", "Русский") == "English")
precondition(Opengram.localWriteMode(a) == false)
Opengram.options = ["premium-11", "russian"]
precondition(Opengram.text("English", "Русский") == "Русский")
precondition(Opengram.localWriteMode(a) == true)
precondition(Opengram.localWriteMode(b) == false)
precondition(Opengram.hideAds(for: a) && !Opengram.hideAds(for: b))
let e = "10 · Удалено\nЧат 23 · № 5 · media\n[og:cached]\nЧат · Удалено"
precondition(Opengram.displayEvent(e, russian: false) == "10 · Deleted\nChat 23 · № 5\nCached media\nЧат · Удалено")
precondition(Opengram.displayEvent(e, russian: true) == "10 · Удалено\nЧат 23 · № 5\nМедиа из кэша\nЧат · Удалено")
print("Local preferences, isolation and localization checks passed")
"""
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "main.swift"
    path.write_text(program)
    subprocess.run(["xcrun", "swift", "-swift-version", "5", str(path)], check=True)
