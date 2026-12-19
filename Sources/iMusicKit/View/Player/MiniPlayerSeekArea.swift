#if os(macOS)
import SwiftUI

/// Gives the desktop progress line a full-width pointer target without changing the bar layout.
struct MiniPlayerSeekArea: View {
    /// Shared playback session that owns the actual position and the temporary preview.
    let playback: PlaybackCoordinator
    /// The current mouse sequence, including invalidation until the button is released.
    @State private var scrub = MiniPlayerScrub.idle
    /// SwiftUI resets this flag even when a drag ends without an onEnded callback.
    @GestureState private var dragging = false

    /// Keeps the target within the gap above the transport buttons.
    var body: some View {
        let entryID = MiniPlayerScrub.seekableEntry(in: playback)
        GeometryReader { geometry in
            Color.clear
                .contentShape(Rectangle())
                .gesture(drag(width: geometry.size.width))
        }
        .frame(height: 12)
        .accessibilityRepresentation {
            PlaybackPositionSlider(playback: playback)
                .accessibilityIdentifier("miniPlayer.seek")
        }
        .disabled(entryID == nil)
        .onChange(of: entryID) { _, _ in scrub.invalidate(on: playback) }
        .onChange(of: dragging) { _, active in
            if !active { scrub.cancel(on: playback) }
        }
        .onDisappear { scrub.cancel(on: playback) }
    }

    private func drag(width: CGFloat) -> some Gesture {
        DragGesture(minimumDistance: 0)
            .updating($dragging) { _, active, _ in active = true }
            .onChanged { value in
                guard width > 0 else { return }
                scrub.preview(value.location.x / width, on: playback)
            }
            .onEnded { value in
                guard width > 0 else {
                    scrub.cancel(on: playback)
                    return
                }
                scrub.finish(value.location.x / width, on: playback)
            }
    }
}

/// Keeps a single mouse gesture bound to its original queue occurrence, including repeated songs.
@MainActor enum MiniPlayerScrub {
    case idle
    case active(UUID)
    case invalidated

    /// A source being prepared can already have a duration but still starts at its original offset.
    static func seekableEntry(in playback: PlaybackCoordinator) -> UUID? {
        guard playback.canSeek, playback.status != .preparing else { return nil }
        return playback.session.currentID
    }

    mutating func preview(_ fraction: Double, on playback: PlaybackCoordinator) {
        guard let id = Self.seekableEntry(in: playback), fraction.isFinite else {
            cancel(on: playback)
            self = .invalidated
            return
        }
        switch self {
        case .idle where playback.timeline.preview == nil:
            self = .active(id)
        case .active(let original) where original == id && playback.timeline.preview != nil:
            break
        default:
            self = .invalidated
            return
        }
        playback.beginScrubbing(fraction: fraction)
    }

    mutating func finish(_ fraction: Double, on playback: PlaybackCoordinator) {
        defer { self = .idle }
        guard case .active = self else { return }
        preview(fraction, on: playback)
        if case .active = self { playback.endScrubbing() }
    }

    /// Ignore further mouse movement until release even if the original entry becomes active again.
    mutating func invalidate(on playback: PlaybackCoordinator) {
        guard case .active = self else { return }
        cancel(on: playback)
        self = .invalidated
    }

    mutating func cancel(on playback: PlaybackCoordinator) {
        if case .active(let id) = self, id == playback.session.currentID {
            playback.cancelScrubbing()
        }
        self = .idle
    }
}
#endif
