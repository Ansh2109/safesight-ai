import { it, expect } from "vitest";
import { acceptChange } from "./events";
it("ignores duplicate or stale sequence numbers", () => {
  expect(acceptChange(3, { seq: 3, action: "confirmed" }, 20000)).toBeNull();
  expect(acceptChange(3, { seq: 1 }, 20000)).toBeNull();
});
it("starts from the cursor and silences delayed events", () => {
  expect(acceptChange(-1, { cursor: 2 }, 20000)?.next).toBe(2);
  expect(
    acceptChange(2, { seq: 3, action: "confirmed", created: 10 }, 20000)?.sound,
  ).toBe(false);
  expect(
    acceptChange(3, { seq: 4, action: "confirmed", created: 19 }, 20000)?.sound,
  ).toBe(true);
  expect(
    acceptChange(4, { seq: 5, action: "reviewed", created: 19 }, 20000)?.notify,
  ).toBe(false);
});
it("notifies only for fresh reminders", () => {
  expect(
    acceptChange(1, { seq: 2, action: "reminder", created: 30 }, 31000)?.notify,
  ).toBe(true);
  expect(
    acceptChange(1, { seq: 2, action: "reminder", created: 30 }, 41000)?.notify,
  ).toBe(false);
});
