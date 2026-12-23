import { useLayoutEffect, useRef } from "react";
import { base } from "../services/api";

// Removing an <img> from the page can leave an in-flight multipart request open.
// Detach its source before unmount, and use a fresh URL for every subscription.
export function CameraStream({
  camera,
  session,
  alt,
  onError,
}: {
  camera: string;
  session: string;
  alt: string;
  onError?: () => void;
}) {
  const ref = useRef<HTMLImageElement>(null);
  useLayoutEffect(() => {
    const image = ref.current!;
    const params = new URLSearchParams({
      capture: session,
      stream: crypto.randomUUID(),
    });
    image.src = base + "/cameras/" + camera + "/stream?" + params;
    return () => image.removeAttribute("src");
  }, [camera, session]);
  return <img ref={ref} alt={alt} onError={onError} />;
}
