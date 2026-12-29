
import React from "react";

/*
  KLYRITH RESPONSE RENDERER

  Converts common Markdown structures into Klyrith's
  own presentation without changing the original answer.
*/

function renderInline(text, keyPrefix = "inline") {
  const pattern =
    /(\*\*[^*]+\*\*|__[^_]+__|~~[^~]+~~|`[^`]+`|\*[^*\n]+\*|_[^_\n]+_|\[[^\]]+\]\(https?:\/\/[^)\s]+\)|\[(?:S|s)\d+\])/g;

  const parts = String(text).split(pattern);

  return parts.map((part, index) => {
    const key = `${keyPrefix}-${index}`;

    if (/^\*\*[\s\S]+\*\*$/.test(part) || /^__[\s\S]+__$/.test(part)) {
      return <strong key={key}>{part.slice(2, -2)}</strong>;
    }

    if (/^~~[\s\S]+~~$/.test(part)) {
      return <del key={key}>{part.slice(2, -2)}</del>;
    }

    if (/^`[^`]+`$/.test(part)) {
      return <code className="klyrith-inline-code" key={key}>{part.slice(1, -1)}</code>;
    }

    if (/^\*[^*\n]+\*$/.test(part) || /^_[^_\n]+_$/.test(part)) {
      return <em key={key}>{part.slice(1, -1)}</em>;
    }

    const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/);

    if (linkMatch) {
      return (
        <a
          key={key}
          href={linkMatch[2]}
          target="_blank"
          rel="noopener noreferrer"
        >
          {linkMatch[1]}
        </a>
      );
    }

    if (/^\[(?:S|s)\d+\]$/.test(part)) {
      return (
        <span className="klyrith-inline-citation" key={key}>
          {part.toUpperCase()}
        </span>
      );
    }

    return part;
  });
}

function isHorizontalRule(line) {
  return /^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(line);
}

function getListItem(line) {
  const unordered = line.match(/^\s{0,3}[-*+]\s+(.+)$/);

  if (unordered) {
    return {
      type: "unordered",
      content: unordered[1],
    };
  }

  const ordered = line.match(/^\s{0,3}\d+[.)]\s+(.+)$/);

  if (ordered) {
    return {
      type: "ordered",
      content: ordered[1],
    };
  }

  return null;
}

function ResponseRenderer({ content = "" }) {
  const lines = String(content).replace(/\r\n/g, "\n").split("\n");
  const blocks = [];

  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    const trimmed = line.trim();

    if (!trimmed || isHorizontalRule(line)) {
      index += 1;
      continue;
    }

    // Fenced code blocks
    if (/^\s*```/.test(line)) {
      const language = line.match(/^\s*```([\w+-]*)/)?.[1] || "";
      const codeLines = [];

      index += 1;

      while (index < lines.length && !/^\s*```/.test(lines[index])) {
        codeLines.push(lines[index]);
        index += 1;
      }

      if (index < lines.length) index += 1;

      blocks.push({
        type: "code",
        language,
        content: codeLines.join("\n"),
      });

      continue;
    }

    // Headings
    const heading = trimmed.match(/^(#{1,6})\s+(.+)$/);

    if (heading) {
      blocks.push({
        type: "heading",
        level: heading[1].length,
        content: heading[2].replace(/\s+#+$/, ""),
      });

      index += 1;
      continue;
    }

    // Blockquotes
    if (/^>\s?/.test(trimmed)) {
      const quoteLines = [];

      while (index < lines.length && /^>\s?/.test(lines[index].trim())) {
        quoteLines.push(lines[index].trim().replace(/^>\s?/, ""));
        index += 1;
      }

      blocks.push({
        type: "quote",
        content: quoteLines.join(" "),
      });

      continue;
    }

    // Lists
    const firstItem = getListItem(line);

    if (firstItem) {
      const listType = firstItem.type;
      const items = [];

      while (index < lines.length) {
        const item = getListItem(lines[index]);

        if (!item || item.type !== listType) break;

        items.push(item.content);
        index += 1;
      }

      blocks.push({
        type: "list",
        listType,
        items,
      });

      continue;
    }

    // Paragraphs
    const paragraphLines = [];

    while (index < lines.length) {
      const current = lines[index];
      const currentTrimmed = current.trim();

      if (
        !currentTrimmed ||
        isHorizontalRule(current) ||
        /^\s*```/.test(current) ||
        /^(#{1,6})\s+/.test(currentTrimmed) ||
        /^>\s?/.test(currentTrimmed) ||
        getListItem(current)
      ) {
        break;
      }

      paragraphLines.push(currentTrimmed);
      index += 1;
    }

    if (paragraphLines.length) {
      blocks.push({
        type: "paragraph",
        content: paragraphLines.join(" "),
      });
    } else {
      // Prevent an unexpected parsing loop.
      index += 1;
    }
  }

  if (!blocks.length) return null;

  return (
    <div className="klyrith-response">
      {blocks.map((block, blockIndex) => {
        const key = `block-${blockIndex}`;

        if (block.type === "heading") {
          const HeadingTag = block.level <= 2 ? "h3" : "h4";

          return (
            <HeadingTag className="klyrith-response-heading" key={key}>
              {renderInline(block.content, key)}
            </HeadingTag>
          );
        }

        if (block.type === "paragraph") {
          return (
            <p className="klyrith-response-paragraph" key={key}>
              {renderInline(block.content, key)}
            </p>
          );
        }

        if (block.type === "quote") {
          return (
            <blockquote className="klyrith-response-quote" key={key}>
              {renderInline(block.content, key)}
            </blockquote>
          );
        }

        if (block.type === "list") {
          const ListTag = block.listType === "ordered" ? "ol" : "ul";

          return (
            <ListTag className="klyrith-response-list" key={key}>
              {block.items.map((item, itemIndex) => (
                <li key={`${key}-${itemIndex}`}>
                  {renderInline(item, `${key}-item-${itemIndex}`)}
                </li>
              ))}
            </ListTag>
          );
        }

        if (block.type === "code") {
          return (
            <div className="klyrith-code-block" key={key}>
              {block.language && (
                <div className="klyrith-code-language">
                  {block.language}
                </div>
              )}

              <pre>
                <code>{block.content}</code>
              </pre>
            </div>
          );
        }

        return null;
      })}
    </div>
  );
}

export default ResponseRenderer;
