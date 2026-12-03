import { nextStage, notesRequired } from "@/lib/rules";

describe("delivery transitions", () => {
  it("only moves one stage forward", () => {
    expect(nextStage("dispatched")?.value).toBe("in_transit");
    expect(nextStage("In transit")?.value).toBe("received");
    expect(nextStage("received")).toBeNull();
  });
});

describe("review notes", () => {
  it("requires notes for rejection", () => expect(notesRequired("rejected", "Looks normal")).toBe(true));
  it("requires notes to accept a flagged image", () => expect(notesRequired("accepted", "Needs review")).toBe(true));
  it("does not require notes to accept a normal image", () => expect(notesRequired("accepted", "Looks normal")).toBe(false));
});
