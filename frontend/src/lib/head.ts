export const pageHead = (title: string, description: string) => () => ({
  meta: [
    { title: `${title} — QualityVision` },
    { name: "description", content: description },
    { property: "og:title", content: `${title} — QualityVision` },
    { property: "og:description", content: description },
    { property: "og:type", content: "website" },
    { name: "twitter:card", content: "summary" },
  ],
});
export const newSearch = (s: Record<string, unknown>): { new?: number } => (s["new"] ? { new: 1 } : {});
