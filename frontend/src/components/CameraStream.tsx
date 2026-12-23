import { useLayoutEffect, useRef } from "react";
import { base } from "../services/api";

// MJPEG does not expose a video frame callback. Compare a tiny, in-memory
// sample of the image the browser actually drew. Nothing leaves this tab.
function sampleDisplay(
  image: HTMLImageElement,
  report: (fps: number | null) => void,
) {
  const canvas = document.createElement("canvas");
  canvas.width = 48;
  canvas.height = 27;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) return;
  let previous: number | undefined,
    last = 0,
    start = 0,
    count = 0,
    handle = 0;
  const sample = (time: number) => {
    handle = requestAnimationFrame(sample);
    if (time - last < 24 || !image.naturalWidth) return;
    last = time;
    ctx.drawImage(image, 0, 0, 48, 27);
    const pixels = ctx.getImageData(0, 0, 48, 27).data;
    let hash = 2166136261;
    for (let i = 0; i < pixels.length; i += 4)
      hash = Math.imul(hash ^ pixels[i], 16777619);
    if (previous === undefined) start = time;
    else if (hash !== previous) count++;
    previous = hash;
    if (time - start >= 2000) {
      report(Math.round((count * 10000) / (time - start)) / 10);
      start = time;
      count = 0;
    }
  };
  function reset() {
    count = 0;
    previous = undefined;
    report(null);
  }
  document.addEventListener("visibilitychange", reset);
  handle = requestAnimationFrame(sample);
  return () => {
    cancelAnimationFrame(handle);
    document.removeEventListener("visibilitychange", reset);
    report(null);
  };
}

// Removing an <img> from the page can leave an in-flight multipart request open.
// Detach its source before unmount, and use a fresh URL for every subscription.
export function CameraStream({
  camera,
  session,
  alt,
  preview = false,
  onRate,
  onError,
}: {
  camera: string;
  session: string;
  alt: string;
  preview?: boolean;
  onRate?: (fps: number | null) => void;
  onError?: () => void;
}) {
  const ref = useRef<HTMLImageElement>(null);
  useLayoutEffect(() => {
    const image = ref.current!;
    const params = new URLSearchParams({
      capture: session,
      preview: String(preview),
      stream: crypto.randomUUID(),
    });
    image.src = base + "/cameras/" + camera + "/stream?" + params;
    const stop = onRate && sampleDisplay(image, onRate);
    return () => {
      stop?.();
      image.removeAttribute("src");
    };
  }, [camera, session, preview, onRate]);
  return <img ref={ref} alt={alt} onError={onError} />;
}
