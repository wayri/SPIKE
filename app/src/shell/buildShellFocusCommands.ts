// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 Yawar B (wayri) and SPIKE contributors
/**
 * Projects `SPIKE_BASE_COMMANDS` (5 flat top menus: File, Edit, View, Study,
 * Tools; <= 3 depth common, <= 5 expert) into live `FocusCommand[]` entries
 * wired directly to App callbacks without duplicating nested Classic wrappers.
 */
import * as icons from "../icons";
import type { LucideIcon } from "../icons";
import {
  SPIKE_BASE_COMMANDS,
  buildMenuTree,
  type CommandContext,
  type CommandDefinition,
  type MenuTreeNode,
} from "../commandRegistry";
import type { FocusCommand } from "../focusCommands";

export type ShellCommandHandlers = Partial<Record<string, () => void | Promise<void>>>;

function iconComponent(name: string): LucideIcon | undefined {
  const candidate = (icons as Record<string, unknown>)[name];
  return candidate as LucideIcon | undefined;
}

function menuNodeToFocusCommand(
  node: MenuTreeNode,
  handlers: ShellCommandHandlers,
): FocusCommand | null {
  if (node.command) {
    const cmd: CommandDefinition = node.command;
    const handler = handlers[cmd.id];
    if (!handler) return null;
    return {
      id: cmd.id,
      label: node.label,
      icon: iconComponent(cmd.iconName),
      description: cmd.description,
      shortcut: cmd.shortcut,
      disabled: node.enabled === false,
      run: handler,
    };
  }
  const children = node.children
    .map(child => menuNodeToFocusCommand(child, handlers))
    .filter((item): item is FocusCommand => item !== null);
  if (!children.length) return null;
  return {
    id: node.id,
    label: node.label,
    children,
  };
}

export function buildShellFocusCommands(
  ctx: CommandContext,
  handlers: ShellCommandHandlers,
  extras?: {
    openPanels?: FocusCommand;
    restoreTools?: FocusCommand;
    hidePanels?: FocusCommand;
    installedExtensions?: readonly FocusCommand[];
  },
): FocusCommand[] {
  const tree = buildMenuTree(SPIKE_BASE_COMMANDS, ctx);
  const menus = tree
    .map(node => menuNodeToFocusCommand(node, handlers))
    .filter((item): item is FocusCommand => item !== null);

  const toolsMenu = menus.find(item => item.id === "menu:tools");
  if (toolsMenu && toolsMenu.children) {
    const merged: FocusCommand[] = [...toolsMenu.children];
    if (extras?.installedExtensions?.length) {
      merged.push({
        id: "tools.installed_extensions",
        label: "Installed extensions",
        icon: icons.Puzzle,
        children: [...extras.installedExtensions],
      });
    }
    if (extras?.openPanels?.children?.length) {
      merged.push({ ...extras.openPanels, id: "tools.open_panels", label: "Open panels" });
    }
    if (extras?.restoreTools?.children?.length) {
      merged.push({ ...extras.restoreTools, id: "tools.restore_windows", label: "Windows & tools" });
    }
    if (extras?.hidePanels) {
      merged.push(extras.hidePanels);
    }
    toolsMenu.children = merged;
  }

  return menus;
}

export const CLEAN_FOCUS_MENU_SECTIONS: Readonly<Record<string, string>> = {
  File: "menu:file",
  Edit: "menu:edit",
  View: "menu:view",
  Analysis: "menu:study",
  Study: "menu:study",
  Reports: "menu:study",
  Project: "menu:file",
  Tools: "menu:tools",
  Extensions: "menu:tools",
  Help: "menu:tools",
};
