import { useMemo } from "react";
import clsx from "clsx";
import { renderMarkdown } from "@/lib/markdown";

export function Markdown({
  content,
  className,
  onWikilink,
}: {
  content: string;
  className?: string;
  onWikilink?: (target: string) => void;
}) {
  const html = useMemo(() => renderMarkdown(content), [content]);
  return (
    <div
      className={clsx("prose-pkge", className)}
      onClick={(event) => {
        const target = (event.target as HTMLElement).closest("[data-wikilink]");
        if (target && onWikilink) {
          event.preventDefault();
          onWikilink(target.getAttribute("data-wikilink") || "");
        }
      }}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
