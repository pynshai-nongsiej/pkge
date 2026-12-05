import { describe, expect, it } from "vitest";
import { formatBytes, formatDate, formatNumber, timeAgo, titleCase, truncate } from "@/lib/format";
import { entityMeta, relationshipLabel } from "@/lib/entityMeta";
import { renderMarkdown, stripMarkdown } from "@/lib/markdown";

describe("format helpers", () => {
  it("formats bytes across units", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(5 * 1024 * 1024)).toBe("5.0 MB");
  });

  it("formats numbers and titles", () => {
    expect(formatNumber(12345)).toBe("12,345");
    expect(titleCase("works_at")).toBe("Works At");
  });

  it("truncates long text", () => {
    expect(truncate("hello world", 5)).toBe("hell…");
    expect(truncate("short", 20)).toBe("short");
  });

  it("formats dates and relative times", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate("2026-01-15T10:00:00")).toContain("2026");
    const justNow = new Date().toISOString();
    expect(timeAgo(justNow)).toBe("just now");
  });
});

describe("entity metadata", () => {
  it("returns known types and a safe fallback", () => {
    expect(entityMeta("Person").label).toBe("Person");
    expect(entityMeta("ProgrammingLanguage").label).toBe("Language");
    expect(entityMeta("Unknown").color).toBe("#8b98ad");
    expect(entityMeta(undefined).label).toBe("Unknown");
  });

  it("humanizes relationship types", () => {
    expect(relationshipLabel("WORKS_AT")).toBe("Works At");
  });
});

describe("markdown rendering", () => {
  it("renders markdown and wikilinks", () => {
    const html = renderMarkdown("**bold** and [[Python|the language]]");
    expect(html).toContain("<strong>bold</strong>");
    expect(html).toContain('data-wikilink="Python"');
    expect(html).toContain("the language");
  });

  it("strips dangerous HTML", () => {
    const html = renderMarkdown('<script>alert("xss")</script> safe');
    expect(html).not.toContain("<script");
    expect(html).toContain("safe");
  });

  it("strips markdown for excerpts", () => {
    expect(stripMarkdown("# Title\n\nSome **bold** text [[Link]]")).toContain("Title");
    expect(stripMarkdown("# Title\n\nSome **bold** text [[Link]]")).toContain("Link");
  });
});
