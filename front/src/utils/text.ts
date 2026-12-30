import GithubSlugger from "github-slugger";
import type { TocItem, WikiLevel } from "@/types";

export function formatLevel(level?: WikiLevel | null): string {
  if (level === "Beginner") return "入门";
  if (level === "Intermediate") return "中级";
  if (level === "Advanced") return "高级";
  return level || "未标注";
}

export function calculateReadingTime(content: string): number {
  const cleaned = content
    .replace(/```[\s\S]*?```/g, "")
    .replace(/`[^`]+`/g, "")
    .replace(/\[([^\]]+)]\([^)]+\)/g, "$1")
    .replace(/[#*_~>|-]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  const chineseChars = cleaned.match(/[\u4e00-\u9fff]/g)?.length ?? 0;
  const englishWords = cleaned.match(/[A-Za-z]+/g)?.length ?? 0;
  return Math.max(1, Math.ceil(chineseChars / 350 + englishWords / 200));
}

export function extractToc(content: string): TocItem[] {
  const slugger = new GithubSlugger();
  const items: TocItem[] = [];
  const withoutCode = content.replace(/```[\s\S]*?```/g, "");
  const headingRegex = /^(#{2,4})\s+(.+)$/gm;
  let match: RegExpExecArray | null;

  while ((match = headingRegex.exec(withoutCode)) !== null) {
    const text = match[2].replace(/[#`*_~[\]()]/g, "").trim();
    if (!text) continue;
    items.push({
      id: slugger.slug(text),
      text,
      level: match[1].length,
    });
  }

  return items;
}
