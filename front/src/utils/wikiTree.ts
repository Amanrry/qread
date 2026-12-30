import type { TreeNode, WikiPage } from "@/types";

const DEFAULT_SECTION = "Wiki";

export function buildWikiTree(pages: WikiPage[]): TreeNode[] {
  const sections = new Map<string, TreeNode>();
  const groups = new Map<string, TreeNode>();

  for (const page of pages) {
    const sectionTitle = page.section?.trim() || DEFAULT_SECTION;
    const sectionId = `section:${sectionTitle}`;
    let section = sections.get(sectionId);

    if (!section) {
      section = {
        type: "section",
        id: sectionId,
        title: sectionTitle,
        children: [],
      };
      sections.set(sectionId, section);
    }

    if (page.group?.trim()) {
      const groupTitle = page.group.trim();
      const groupId = `group:${sectionTitle}:${groupTitle}`;
      let group = groups.get(groupId);

      if (!group) {
        group = {
          type: "group",
          id: groupId,
          title: groupTitle,
          children: [],
        };
        groups.set(groupId, group);
        section.children?.push(group);
      }

      group.children?.push({
        type: "page",
        id: `page:${page.slug}`,
        title: page.title,
        page,
      });
      continue;
    }

    section.children?.push({
      type: "page",
      id: `page:${page.slug}`,
      title: page.title,
      page,
    });
  }

  return Array.from(sections.values());
}

export function collectExpandableIds(nodes: TreeNode[], currentSlug?: string): Set<string> {
  const ids = new Set<string>();
  if (!currentSlug) return ids;

  const visit = (items: TreeNode[]): boolean => {
    let hasActive = false;

    for (const item of items) {
      if (item.type === "page" && item.page?.slug === currentSlug) {
        hasActive = true;
      }

      if (item.children && visit(item.children)) {
        hasActive = true;
        if (item.type === "group") ids.add(item.id);
      }
    }

    return hasActive;
  };

  visit(nodes);
  return ids;
}
