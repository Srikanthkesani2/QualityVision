import { useRef, useState } from "react";
import { assetUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";

interface Marker {
  id: string;
  timestamp: number;
  detail: string;
}

export function EvidenceTimeline({ markers, video }: { markers: Marker[]; video?: string | null }) {
  const player = useRef<HTMLVideoElement>(null);
  const seek = useRef<number | null>(null);
  const [selected, setSelected] = useState(0);
  const activeIndex = Math.min(selected, markers.length - 1);
  if (!markers.length) return null;

  function select(index: number) {
    const marker = markers[index];
    if (!marker) return;
    setSelected(index);
    if (player.current && Number.isFinite(player.current.duration)) {
      player.current.currentTime = Math.min(marker.timestamp / 1000, player.current.duration);
    } else {
      seek.current = marker.timestamp / 1000;
    }
    const evidence = document.getElementById(marker.id);
    if (evidence instanceof HTMLDetailsElement) evidence.open = true;
    evidence?.scrollIntoView({ behavior: "auto", block: "nearest" });
  }

  return (
    <section className="space-y-2 border border-border p-3" aria-label="Recorded evidence timeline">
      {video && (
        <video
          ref={player}
          controls
          playsInline
          preload="metadata"
          className="max-h-64 max-w-full"
          aria-label="Original recorded video"
          src={assetUrl(video) ?? undefined}
          onLoadedMetadata={() => {
            if (seek.current !== null && player.current) {
              player.current.currentTime = Math.min(seek.current, player.current.duration);
              seek.current = null;
            }
          }}
        />
      )}
      <label className="block text-sm">
        Jump to recorded evidence
        <input
          className="block w-full"
          type="range"
          min={0}
          max={Math.max(1, markers.length - 1)}
          disabled={markers.length === 1}
          value={activeIndex}
          onChange={(event) => select(Number(event.target.value))}
          aria-valuetext={`${((markers[activeIndex]?.timestamp ?? 0) / 1000).toFixed(2)} seconds`}
        />
      </label>
      <div className="flex max-w-full flex-wrap gap-1">
        {markers.map((marker, index) => (
          <Button
            type="button"
            variant="outline"
            size="sm"
            key={marker.id}
            aria-pressed={index === activeIndex}
            onClick={() => select(index)}
            aria-label={`${(marker.timestamp / 1000).toFixed(2)} seconds · ${marker.detail}`}
          >
            {(marker.timestamp / 1000).toFixed(2)} s · {marker.detail}
          </Button>
        ))}
      </div>
    </section>
  );
}
