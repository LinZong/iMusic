import SwiftUI

struct SeekBar: View {
    /// Playback timeline and seek commands used to keep drag previews separate from engine time.
    @Bindable var playback: PlaybackCoordinator
    /// Combines the native position control with elapsed and total times.
    var body: some View {
        VStack(spacing: 4) {
            PlaybackPositionSlider(playback: playback)
                .accessibilityIdentifier("player.seek")
            HStack {
                Text(musicTime(playback.timeline.displayedTime))
                    .accessibilityIdentifier("player.elapsed")
                Spacer()
                Text(musicTime(playback.timeline.duration))
                    .accessibilityLabel(
                        L10n.text(
                            "format.duration.total",
                            String(describing: musicTime(playback.timeline.duration))
                        )
                    )
            }
            .font(.caption).monospacedDigit().foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity).clipped()
    }
}

/// Native seek control, also used as the accessible representation of the desktop progress line.
struct PlaybackPositionSlider: View {
    /// Single session shared with the time labels and all other playback surfaces.
    let playback: PlaybackCoordinator
    /// Whether a slider drag preview is active and must be committed when editing ends.
    @State private var isDragging = false

    /// Commits keyboard and accessibility adjustments immediately, and drags only on release.
    var body: some View {
        Slider(
            value: Binding(
                get: { playback.timeline.fraction },
                set: {
                    playback.beginScrubbing(fraction: $0)
                    // Keyboard and accessibility adjustments may have no drag-end event.
                    if !isDragging { playback.endScrubbing() }
                }
            ),
            in: 0...1,
            onEditingChanged: { editing in
                isDragging = editing
                if !editing { playback.endScrubbing() }
            }
        )
        .disabled(!playback.canSeek)
        .accessibilityLabel(L10n.text("Playback Position"))
        .accessibilityValue(
            L10n.text(
                "format.playback.position",
                String(describing: musicTime(playback.timeline.displayedTime)),
                String(describing: musicTime(playback.timeline.duration))
            )
        )
        .accessibilityAdjustableAction { direction in
            guard playback.canSeek else { return }
            switch direction {
            case .increment: playback.skip(seconds: 5)
            case .decrement: playback.skip(seconds: -5)
            @unknown default: break
            }
        }
    }
}
