export type Change = {
  seq?: number;
  cursor?: number;
  action?: string;
  created?: number;
};
// Replayed changes should refresh the history without sounding old alarms.
export function acceptChange(previous: number, event: Change, now: number) {
  if (event.cursor !== undefined)
    return { next: event.cursor, notify: false, sound: false };
  if (event.seq === undefined || event.seq <= previous) return null;
  const notify =
    event.action === "confirmed" ||
    (event.action === "reminder" &&
      !!event.created &&
      now - event.created * 1000 < 4000);
  return {
    next: event.seq,
    notify,
    sound: notify && !!event.created && now - event.created * 1000 < 4000,
  };
}
