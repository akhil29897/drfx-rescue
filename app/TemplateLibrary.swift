// Template Library: install, remove and check archived DaVinci Resolve template packs.
// Part of drfx-rescue. Build: app/build.sh <output folder>
import AppKit
import CoreText
import SwiftUI

// MARK: - Model

struct Pack: Codable, Identifiable, Hashable {
    var file: String
    var name: String
    var group: String
    var titles: Int
    var effects: Int
    var transitions: Int
    var fonts: [String]
    var preview: String?
    var original_size: Int64
    var grouped_size: Int64
    var id: String { file }

    var counts: String {
        [(titles, "title"), (effects, "effect"), (transitions, "transition")]
            .filter { $0.0 > 0 }
            .map { "\($0.0) \($0.1)\($0.0 == 1 ? "" : "s")" }
            .joined(separator: " · ")
    }
}

struct PackIndex: Codable {
    var vendor: String?
    var groups: [String]
    var packs: [Pack]
    var archive_index: String?
}

struct FontRow: Codable {
    var family: String
    var style: String
    var archived_as: String?
}

enum InstallState {
    case notInstalled, grouped, original, modified

    var label: String {
        switch self {
        case .notInstalled: return "Not installed"
        case .grouped: return "Installed, grouped"
        case .original: return "Installed, original layout"
        case .modified: return "Installed, changed"
        }
    }

    var color: Color {
        switch self {
        case .notInstalled: return .secondary
        case .grouped: return .green
        case .original: return .blue
        case .modified: return .orange
        }
    }
}

enum Layout { case grouped, original
    var folder: String { self == .grouped ? "Grouped packs" : "Original packs" }
}

let resolveBundleID = "com.blackmagic-design.DaVinciResolve"

// MARK: - Library

@MainActor
final class Library: ObservableObject {
    @Published var root: URL?
    @Published var index: PackIndex?
    @Published var states: [String: InstallState] = [:]
    @Published var resolveOpen = false
    @Published var busy: String?
    @Published var notice: String?
    @Published var banner: String?
    @Published var checkOutput: String?

    let target: URL
    let fontsTarget: URL
    private var previews: [String: NSImage] = [:]

    init() {
        let env = ProcessInfo.processInfo.environment
        target = URL(fileURLWithPath: env["TL_TARGET"] ?? NSHomeDirectory()
            + "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates")
        fontsTarget = URL(fileURLWithPath: env["TL_FONTS_TARGET"] ?? NSHomeDirectory() + "/Library/Fonts")
        locate()
        refreshResolve()
        let nc = NSWorkspace.shared.notificationCenter
        for name in [NSWorkspace.didLaunchApplicationNotification, NSWorkspace.didTerminateApplicationNotification] {
            nc.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                Task { @MainActor in self?.refreshResolve() }
            }
        }
    }

    var installedCount: Int { states.values.filter { $0 != .notInstalled }.count }

    func packs(in group: String?) -> [Pack] {
        guard let p = index?.packs else { return [] }
        return group == nil ? p : p.filter { $0.group == group }
    }

    // Find the library folder (the one holding packs.json).
    func locate() {
        let env = ProcessInfo.processInfo.environment
        var candidates: [String] = []
        if let e = env["TL_LIBRARY"] { candidates.append(e) }
        if let saved = UserDefaults.standard.string(forKey: "libraryPath") { candidates.append(saved) }
        candidates.append(Bundle.main.bundleURL.deletingLastPathComponent().appendingPathComponent("Library").path)
        let vols = (try? FileManager.default.contentsOfDirectory(atPath: "/Volumes")) ?? []
        candidates += vols.sorted().map { "/Volumes/\($0)/Library" }
        for c in candidates where FileManager.default.fileExists(atPath: c + "/packs.json") {
            load(URL(fileURLWithPath: c))
            return
        }
    }

    func choose() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.message = "Choose the Library folder on your library disk (it contains packs.json)."
        guard panel.runModal() == .OK, let url = panel.url else { return }
        var u = url
        if !FileManager.default.fileExists(atPath: u.appendingPathComponent("packs.json").path) {
            u = url.appendingPathComponent("Library")
        }
        guard FileManager.default.fileExists(atPath: u.appendingPathComponent("packs.json").path) else {
            notice = "That folder has no packs.json. Choose the Library folder on your library disk."
            return
        }
        UserDefaults.standard.set(u.path, forKey: "libraryPath")
        load(u)
    }

    func load(_ url: URL) {
        do {
            let data = try Data(contentsOf: url.appendingPathComponent("packs.json"))
            index = try JSONDecoder().decode(PackIndex.self, from: data)
            root = url
            refreshStates()
        } catch {
            notice = "Could not read packs.json: \(error.localizedDescription)"
        }
    }

    func show(_ text: String) {
        banner = text
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(8))
            if self.banner == text { self.banner = nil }
        }
    }

    func refreshResolve() {
        // Test-only: ignore Resolve when the app is pointed at a scratch folder (TL_TARGET), never for the real one.
        let env = ProcessInfo.processInfo.environment
        if env["TL_TARGET"] != nil && env["TL_IGNORE_RESOLVE"] == "1" { resolveOpen = false; return }
        resolveOpen = NSWorkspace.shared.runningApplications.contains { $0.bundleIdentifier == resolveBundleID }
    }

    func refreshStates() {
        guard let packs = index?.packs else { return }
        var s: [String: InstallState] = [:]
        for p in packs {
            let path = target.appendingPathComponent(p.file).path
            guard let a = try? FileManager.default.attributesOfItem(atPath: path),
                  let size = (a[.size] as? NSNumber)?.int64Value else {
                s[p.file] = .notInstalled
                continue
            }
            s[p.file] = size == p.grouped_size ? .grouped : size == p.original_size ? .original : .modified
        }
        states = s
    }

    func preview(_ p: Pack) -> NSImage? {
        guard let name = p.preview, let root else { return nil }
        if let img = previews[name] { return img }
        let img = NSImage(contentsOf: root.appendingPathComponent("Previews").appendingPathComponent(name))
        previews[name] = img
        return img
    }

    // MARK: File operations (never while Resolve is open)

    private func guarded(_ what: String, _ work: @escaping @Sendable () throws -> String) {
        refreshResolve()
        guard !resolveOpen else {
            notice = "Quit DaVinci Resolve first. Packs are only installed or removed while Resolve is closed."
            return
        }
        busy = what
        Task.detached {
            let result: String
            do { result = try work() } catch { result = "Stopped: \(error.localizedDescription)" }
            await MainActor.run {
                self.busy = nil
                self.refreshStates()
                if result.hasPrefix("Stopped") { self.notice = result } else { self.show(result) }
            }
        }
    }

    nonisolated private static func place(_ file: String, from root: URL, layout: Layout, into target: URL) throws {
        let fm = FileManager.default
        let src = root.appendingPathComponent(layout.folder).appendingPathComponent(file)
        let dst = target.appendingPathComponent(file)
        try fm.createDirectory(at: target, withIntermediateDirectories: true)
        if fm.fileExists(atPath: dst.path) {
            try fm.trashItem(at: dst, resultingItemURL: nil)
        }
        try fm.copyItem(at: src, to: dst)
    }

    func install(_ packs: [Pack], layout: Layout) {
        guard let root else { return }
        let target = self.target
        let files = packs.map(\.file)
        let what = layout == .grouped ? "grouped" : "in the original layout"
        guarded("Installing \(files.count) pack\(files.count == 1 ? "" : "s")…") {
            for f in files { try Library.place(f, from: root, layout: layout, into: target) }
            return "Installed \(files.count) pack\(files.count == 1 ? "" : "s") \(what). "
                + "Any copies they replaced are in the Trash. Open Resolve to see them."
        }
    }

    func remove(_ packs: [Pack]) {
        let target = self.target
        let files = packs.map(\.file).filter { states[$0] != .notInstalled }
        guard !files.isEmpty else { return }
        guarded("Removing \(files.count) pack\(files.count == 1 ? "" : "s")…") {
            for f in files {
                try FileManager.default.trashItem(at: target.appendingPathComponent(f), resultingItemURL: nil)
            }
            return "Moved \(files.count) pack\(files.count == 1 ? "" : "s") to the Trash. "
                + "Timelines that already use their templates keep working."
        }
    }

    // MARK: Fonts

    func installFonts() {
        guard let root else { return }
        let fontsTarget = self.fontsTarget
        busy = "Checking fonts…"
        Task.detached {
            var msg: String
            do {
                let rows = try JSONDecoder().decode([FontRow].self,
                                                    from: Data(contentsOf: root.appendingPathComponent("Fonts/font_map.json")))
                var have = Set<String>()
                let all = CTFontCollectionCreateFromAvailableFonts(nil)
                if let descs = CTFontCollectionCreateMatchingFontDescriptors(all) as? [CTFontDescriptor] {
                    for d in descs {
                        if let f = CTFontDescriptorCopyAttribute(d, kCTFontFamilyNameAttribute) as? String,
                           let s = CTFontDescriptorCopyAttribute(d, kCTFontStyleNameAttribute) as? String {
                            have.insert("\(f.lowercased())|\(s.lowercased())")
                        }
                    }
                }
                let fm = FileManager.default
                try fm.createDirectory(at: fontsTarget, withIntermediateDirectories: true)
                var copied = Set<String>(), missingBefore = 0
                for r in rows where r.archived_as != nil && !have.contains("\(r.family.lowercased())|\(r.style.lowercased())") {
                    missingBefore += 1
                    let src = root.appendingPathComponent(r.archived_as!)
                    let dst = fontsTarget.appendingPathComponent(src.lastPathComponent)
                    if !fm.fileExists(atPath: dst.path) {
                        try fm.copyItem(at: src, to: dst)
                        copied.insert(src.lastPathComponent)
                    }
                }
                msg = missingBefore == 0
                    ? "All \(rows.count) fonts the templates use are already installed."
                    : "Installed \(copied.count) font file\(copied.count == 1 ? "" : "s") for \(missingBefore) missing styles. Restart Resolve to use them."
            } catch {
                msg = "Fonts stopped: \(error.localizedDescription)"
            }
            let m = msg
            await MainActor.run { self.busy = nil; if m.hasPrefix("Fonts stopped") { self.notice = m } else { self.show(m) } }
        }
    }

    // MARK: Resolve update check

    func runCheck(baseline: Bool = false) {
        guard let root else { return }
        let target = self.target
        busy = baseline ? "Saving baseline…" : "Checking against Resolve…"
        Task.detached {
            let p = Process()
            p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
            p.arguments = [root.appendingPathComponent("tools/check_resolve.py").path] + (baseline ? ["--baseline"] : [])
            var env = ProcessInfo.processInfo.environment
            env["TL_TARGET"] = target.path
            p.environment = env
            let pipe = Pipe()
            p.standardOutput = pipe
            p.standardError = pipe
            var out: String
            do {
                try p.run()
                let data = pipe.fileHandleForReading.readDataToEndOfFile()
                p.waitUntilExit()
                out = String(decoding: data, as: UTF8.self)
            } catch {
                out = "Could not run the check: \(error.localizedDescription)\nIt needs python3 (Xcode Command Line Tools)."
            }
            let o = out
            await MainActor.run { self.busy = nil; self.checkOutput = o }
        }
    }

    var vendor: String { index?.vendor.flatMap { $0.isEmpty ? nil : $0 } ?? "Vendor" }

    var archiveIndex: URL? {
        guard let p = index?.archive_index else { return nil }
        let u = URL(fileURLWithPath: p)
        return FileManager.default.fileExists(atPath: u.path) ? u : nil
    }
}

// MARK: - Views

func icon(for group: String) -> String {
    switch group {
    case "Titles & Text": return "textformat"
    case "Logos & Intros": return "sparkles"
    case "Transitions": return "arrow.left.arrow.right"
    case "Film Looks & Styles": return "film"
    case "Creator & Social": return "person.crop.rectangle"
    case "Explainers & Business": return "rectangle.on.rectangle"
    case "Story Themes": return "book"
    case "Camera & Motion Tools": return "camera"
    default: return "folder"
    }
}

enum Confirm: Identifiable {
    case installAll, restoreOriginal, removeAll([Pack], String)
    var id: String {
        switch self {
        case .installAll: return "a"
        case .restoreOriginal: return "b"
        case .removeAll(_, let s): return "c" + s
        }
    }
}

struct ContentView: View {
    @EnvironmentObject var lib: Library
    @State private var selection: String? = "All Packs"
    @State private var search = ""
    @State private var confirm: Confirm?

    var group: String? { selection == "All Packs" ? nil : selection }

    var shown: [Pack] {
        let p = lib.packs(in: group)
        let q = search.trimmingCharacters(in: .whitespaces).lowercased()
        return q.isEmpty ? p : p.filter { ($0.name + " " + $0.group + " " + $0.fonts.joined(separator: " ")).lowercased().contains(q) }
    }

    var body: some View {
        Group {
            if lib.index == nil {
                missingLibrary
            } else {
                NavigationSplitView {
                    sidebar
                } detail: {
                    detail
                }
            }
        }
        .frame(minWidth: 1000, minHeight: 600)
        .overlay {
            if let b = lib.busy {
                ZStack {
                    Color.black.opacity(0.12).ignoresSafeArea()
                    HStack(spacing: 10) { ProgressView().controlSize(.small); Text(b) }
                        .padding(.horizontal, 18).padding(.vertical, 12)
                        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 10))
                }
            }
        }
        .overlay(alignment: .bottom) {
            if let b = lib.banner {
                HStack(alignment: .top, spacing: 10) {
                    Image(systemName: "checkmark.circle.fill").foregroundStyle(.green)
                    Text(b).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 8)
                    Button { lib.banner = nil } label: { Image(systemName: "xmark") }
                        .buttonStyle(.borderless).help("Dismiss")
                }
                .padding(12)
                .frame(maxWidth: 560)
                .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 10))
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.primary.opacity(0.08)))
                .padding(16)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .animation(.easeOut(duration: 0.2), value: lib.banner)
        .alert("Template Library", isPresented: Binding(get: { lib.notice != nil }, set: { if !$0 { lib.notice = nil } })) {
            Button("OK") { lib.notice = nil }
        } message: { Text(lib.notice ?? "") }
        .sheet(isPresented: Binding(get: { lib.checkOutput != nil }, set: { if !$0 { lib.checkOutput = nil } })) {
            CheckSheet(output: lib.checkOutput ?? "")
        }
        .confirmationDialog(confirmTitle, isPresented: Binding(get: { confirm != nil }, set: { if !$0 { confirm = nil } }),
                            presenting: confirm) { c in
            switch c {
            case .installAll:
                Button("Install All \(lib.packs(in: nil).count) Grouped") { lib.install(lib.packs(in: nil), layout: .grouped) }
            case .restoreOriginal:
                Button("Use Original Layout for All") { lib.install(lib.packs(in: nil), layout: .original) }
            case .removeAll(let packs, _):
                Button("Move to Trash", role: .destructive) { lib.remove(packs) }
            }
            Button("Cancel", role: .cancel) {}
        } message: { c in
            switch c {
            case .installAll:
                Text("Resolve will show Titles > \(lib.vendor) > group > pack. Packs already installed move to the Trash and are replaced. Timelines keep working.")
            case .restoreOriginal:
                Text("Puts every pack back exactly as the vendor installed it. The current copies move to the Trash.")
            case .removeAll(let packs, let name):
                Text("Moves \(packs.count) installed pack\(packs.count == 1 ? "" : "s") in \(name) to the Trash. You can reinstall them here any time.")
            }
        }
    }

    var confirmTitle: String {
        switch confirm {
        case .installAll: return "Install every pack, grouped?"
        case .restoreOriginal: return "Go back to the original layout?"
        case .removeAll: return "Remove these packs from Resolve?"
        case nil: return ""
        }
    }

    var missingLibrary: some View {
        VStack(spacing: 14) {
            Image(systemName: "externaldrive").font(.system(size: 40)).foregroundStyle(.secondary)
            Text("Library not found").font(.title2.weight(.semibold))
            Text("Open your library disk image, or choose its Library folder.")
                .foregroundStyle(.secondary)
            Button("Choose Library Folder…") { lib.choose() }.keyboardShortcut(.defaultAction)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    var sidebar: some View {
        List(selection: $selection) {
            row("All Packs", icon: "square.grid.2x2", packs: lib.packs(in: nil)).tag("All Packs")
            Section("Groups") {
                ForEach(lib.index?.groups ?? [], id: \.self) { g in
                    row(g, icon: icon(for: g), packs: lib.packs(in: g)).tag(g)
                }
            }
        }
        .navigationSplitViewColumnWidth(min: 220, ideal: 240)
        .safeAreaInset(edge: .bottom) {
            HStack(spacing: 8) {
                Circle().fill(lib.resolveOpen ? Color.orange : Color.green).frame(width: 8, height: 8)
                Text(lib.resolveOpen ? "Resolve is open. Installing is paused." : "Resolve is closed.")
                    .font(.callout).foregroundStyle(.secondary)
                Spacer()
            }
            .padding(12)
        }
    }

    func row(_ title: String, icon: String, packs: [Pack]) -> some View {
        let n = packs.filter { lib.states[$0.file] != .notInstalled }.count
        return HStack {
            Label(title, systemImage: icon)
            Spacer()
            Text("\(n)/\(packs.count)").font(.callout.monospacedDigit()).foregroundStyle(.secondary)
                .help("\(n) of \(packs.count) packs installed")
        }
    }

    var detail: some View {
        let packs = shown
        return VStack(spacing: 0) {
            HStack(alignment: .firstTextBaseline) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(group ?? "All Packs").font(.title2.weight(.semibold))
                    let all = lib.packs(in: group)
                    let n = all.filter { lib.states[$0.file] != .notInstalled }.count
                    let t = all.reduce(0) { $0 + $1.titles + $1.effects + $1.transitions }
                    Text("\(all.count) packs · \(t) templates · \(n) installed").foregroundStyle(.secondary)
                }
                Spacer()
                if let g = group {
                    let all = lib.packs(in: g)
                    Button("Install Group") { lib.install(all, layout: .grouped) }
                        .disabled(lib.resolveOpen)
                    Button("Remove Group") { confirm = .removeAll(all, g) }
                        .disabled(lib.resolveOpen || !all.contains { lib.states[$0.file] != .notInstalled })
                }
            }
            .padding(.horizontal, 20).padding(.top, 16).padding(.bottom, 12)
            Divider()
            if packs.isEmpty {
                Text("No packs match “\(search)”.").foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                List(packs) { p in PackRow(pack: p) }
                    .listStyle(.inset)
            }
        }
        .searchable(text: $search, placement: .toolbar, prompt: "Search packs or fonts")
        .toolbar {
            ToolbarItemGroup {
                Button { confirm = .installAll } label: { Label("Install All", systemImage: "square.and.arrow.down") }
                    .help("Install every pack, grouped").disabled(lib.resolveOpen)
                Button { lib.installFonts() } label: { Label("Fonts", systemImage: "textformat.size") }
                    .help("Install any fonts the templates need that this Mac is missing")
                Button { lib.runCheck() } label: { Label("Check Resolve", systemImage: "checkmark.shield") }
                    .help("Check after a Resolve update: missing nodes, packs and fonts")
                Menu {
                    Button("Use Original Layout for All…") { confirm = .restoreOriginal }.disabled(lib.resolveOpen)
                    Divider()
                    if let idx = lib.archiveIndex {
                        Button("Browse All Templates") { NSWorkspace.shared.open(idx) }
                    }
                    Button("Show Resolve Templates Folder") { NSWorkspace.shared.open(lib.target) }
                    Button("Show Library Folder") { if let r = lib.root { NSWorkspace.shared.open(r) } }
                    Button("Choose Library Folder…") { lib.choose() }
                    Divider()
                    Button("Refresh") { lib.refreshResolve(); lib.refreshStates() }
                } label: { Label("More", systemImage: "ellipsis.circle") }
            }
        }
    }
}

struct PackRow: View {
    @EnvironmentObject var lib: Library
    let pack: Pack

    var body: some View {
        let state = lib.states[pack.file] ?? .notInstalled
        HStack(spacing: 14) {
            Group {
                if let img = lib.preview(pack) {
                    Image(nsImage: img).resizable().aspectRatio(contentMode: .fill)
                } else {
                    Color(white: 0.15)
                }
            }
            .frame(width: 128, height: 72)
            .background(Color.black)
            .clipShape(RoundedRectangle(cornerRadius: 6))

            VStack(alignment: .leading, spacing: 4) {
                Text(pack.name).font(.headline).lineLimit(1)
                Text(pack.counts).foregroundStyle(.secondary).lineLimit(1)
                if !pack.fonts.isEmpty {
                    Text(fontLine).font(.caption).foregroundStyle(.tertiary).lineLimit(1)
                }
            }
            .layoutPriority(1)
            Spacer(minLength: 12)
            HStack(spacing: 6) {
                Circle().fill(state.color).frame(width: 7, height: 7)
                Text(state.label).font(.callout).foregroundStyle(.secondary)
            }
            .frame(width: 180, alignment: .leading)
            actions(state).frame(width: 120, alignment: .trailing)
        }
        .padding(.vertical, 6)
        .contextMenu {
            Button("Install Grouped") { lib.install([pack], layout: .grouped) }.disabled(lib.resolveOpen)
            Button("Install in Original Layout") { lib.install([pack], layout: .original) }.disabled(lib.resolveOpen)
            Button("Remove from Resolve") { lib.remove([pack]) }.disabled(lib.resolveOpen || state == .notInstalled)
        }
    }

    var fontLine: String {
        let fams = Array(NSOrderedSet(array: pack.fonts.map { $0.components(separatedBy: " ").dropLast().joined(separator: " ") }
            .filter { !$0.isEmpty })) as? [String] ?? []
        return "Fonts: " + fams.prefix(5).joined(separator: ", ") + (fams.count > 5 ? " and \(fams.count - 5) more" : "")
    }

    @ViewBuilder
    func actions(_ state: InstallState) -> some View {
        switch state {
        case .notInstalled:
            Button("Install") { lib.install([pack], layout: .grouped) }.disabled(lib.resolveOpen)
        case .original, .modified:
            Menu("Group It") {
                Button("Install Grouped") { lib.install([pack], layout: .grouped) }
                Button("Remove from Resolve") { lib.remove([pack]) }
            } primaryAction: { lib.install([pack], layout: .grouped) }
            .fixedSize().disabled(lib.resolveOpen)
        case .grouped:
            Menu("Remove") {
                Button("Remove from Resolve") { lib.remove([pack]) }
                Button("Use Original Layout") { lib.install([pack], layout: .original) }
            } primaryAction: { lib.remove([pack]) }
            .fixedSize().disabled(lib.resolveOpen)
        }
    }
}

struct CheckSheet: View {
    @EnvironmentObject var lib: Library
    @Environment(\.dismiss) var dismiss
    let output: String

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Resolve Check").font(.title2.weight(.semibold))
            Text("Run this after every Resolve update. When everything works, save that Resolve as the new baseline.")
                .foregroundStyle(.secondary)
            ScrollView {
                Text(output).font(.system(.callout, design: .monospaced)).textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading).padding(12)
            }
            .background(Color(nsColor: .textBackgroundColor))
            .clipShape(RoundedRectangle(cornerRadius: 8))
            HStack {
                Button("Save This Resolve as Baseline") { dismiss(); lib.runCheck(baseline: true) }
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(20)
        .frame(width: 680, height: 520)
    }
}

@main
struct TemplateLibraryApp: App {
    @StateObject private var lib = Library()

    var body: some Scene {
        WindowGroup("Template Library") {
            ContentView().environmentObject(lib)
        }
        .windowToolbarStyle(.unified)
        .commands {
            CommandMenu("Library") {
                Button("Install All Packs, Grouped") { lib.install(lib.packs(in: nil), layout: .grouped) }
                    .disabled(lib.resolveOpen || lib.index == nil)
                Button("Use Original Layout for All Packs") { lib.install(lib.packs(in: nil), layout: .original) }
                    .disabled(lib.resolveOpen || lib.index == nil)
                Button("Remove All Packs from Resolve") { lib.remove(lib.packs(in: nil)) }
                    .disabled(lib.resolveOpen || lib.index == nil)
                Divider()
                Button("Install Missing Fonts") { lib.installFonts() }.disabled(lib.index == nil)
                Button("Check Resolve…") { lib.runCheck() }.disabled(lib.index == nil)
                Divider()
                Button("Choose Library Folder…") { lib.choose() }
                Button("Refresh") { lib.refreshResolve(); lib.refreshStates() }.keyboardShortcut("r")
            }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {}
