// Resolve each [family, style] pair (JSON array on argv[1]) to the font file
// macOS would use. Prints JSON: [{family, style, file, matched_family, matched_style, exact}]
import CoreText
import Foundation

let data = try! Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
let pairs = try! JSONSerialization.jsonObject(with: data) as! [[String]]
var out: [[String: Any]] = []

// Index every installed face by family + style name.
let all = CTFontCollectionCreateFromAvailableFonts(nil)
let descs = CTFontCollectionCreateMatchingFontDescriptors(all) as! [CTFontDescriptor]
var index: [String: (String, String, String)] = [:]
var families = Set<String>()
for d in descs {
    guard let fam = CTFontDescriptorCopyAttribute(d, kCTFontFamilyNameAttribute) as? String,
          let sty = CTFontDescriptorCopyAttribute(d, kCTFontStyleNameAttribute) as? String,
          let url = CTFontDescriptorCopyAttribute(d, kCTFontURLAttribute) as? URL else { continue }
    families.insert(fam.lowercased())
    let key = "\(fam.lowercased())|\(sty.lowercased())"
    if index[key] == nil { index[key] = (url.path, fam, sty) }
}

for p in pairs {
    let fam = p[0], sty = p[1]
    var row: [String: Any] = ["family": fam, "style": sty]
    if let hit = index["\(fam.lowercased())|\(sty.lowercased())"] {
        row["file"] = hit.0; row["exact"] = true
    } else {
        row["exact"] = false
        row["family_installed"] = families.contains(fam.lowercased())
    }
    out.append(row)
}
let json = try! JSONSerialization.data(withJSONObject: out, options: [.prettyPrinted, .sortedKeys])
print(String(data: json, encoding: .utf8)!)
