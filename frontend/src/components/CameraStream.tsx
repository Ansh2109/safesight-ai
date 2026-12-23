import { useLayoutEffect, useRef } from "react";
import { base } from "../services/api";

// Removing an <img> from the page can leave an in-flight multipart request open.
// Detach its source before unmount, and use a fresh URL for every subscription.
export function CameraStream({
  camera,
  session,
  alt,
  preview = false,
  onError,
}: {
  camera: string;
  session: string;
  alt: string;
  preview?: boolean;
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
    return () => image.removeAttribute("src");
  }, [camera, session, preview]);
  return <img ref={ref} alt={alt} onError={onError} />;
}
