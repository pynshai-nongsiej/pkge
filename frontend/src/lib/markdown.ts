import DOMPurify from "dompurify";
import { marked } from "marked";

marked.setOptions({
  gfm: true,
  breaks: true,
});

/**
 * Render markdown to sanitized HTML and turn [[Wikilinks]] into clickable
 * anchors tagged with data-wikilink so the note view can intercept clicks.
 */
export function renderMarkdown(source: string): string {
  const withLinks = (source || "").replace(
    /\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g,
    (_match, target: string, label?: string) => {
      const safeTarget = target.trim().replace(/"/g, "&quot;");
      const safeLabel = (label || target).trim();
      return `<a class="wikilink" data-wikilink="${safeTarget}">${safeLabel}</a>`;
    },
  );
  const html = marked.parse(withLinks, { async: false }) as string;
  return DOMPurify.sanitize(html, {
    ADD_ATTR: ["data-wikilink"],
    ADD_TAGS: ["iframe"],
    FORBID_TAGS: ["script", "style", "form", "input", "textarea"],
    FORBID_ATTR: ["onerror", "onload", "onclick"],
  });
}

export function stripMarkdown(source: string): string {
  return (source || "")
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/`[^`]*`/g, " ")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ")
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, "$1")
    .replace(/[#>*_~\-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}
