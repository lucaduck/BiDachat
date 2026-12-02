"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { parseWorkspaceRoute, workspaceUrl, type WorkspaceRoute } from "./navigation";

export type Navigate = (
  route: Partial<WorkspaceRoute> & { view: WorkspaceRoute["view"] },
  options?: { replace?: boolean; withinEditor?: boolean; ifCurrentEditor?: string },
) => boolean;

const UNSAVED = "Tienes cambios sin guardar. ¿Salir y descartarlos?";

// Decides whether a Back/Forward traversal may proceed. Set by the workspace.
let traversalGuard: ((target: URL) => boolean) | null = null;

/**
 * Must render in the panel layout's first commit so its popstate listener is
 * registered before the Next.js router's: React runs child effects first. A
 * cancelled traversal stops the event before Next.js renders the previous
 * route and returns to the entry that was left, keeping the draft mounted.
 */
export function TraversalGuard() {
  useEffect(() => {
    let returning = false;
    function onPopState(event: PopStateEvent) {
      if (returning) {
        returning = false;
        event.stopImmediatePropagation();
        return;
      }
      if (traversalGuard && !traversalGuard(new URL(window.location.href))) {
        event.stopImmediatePropagation();
        returning = true;
        window.history.forward();
      }
    }
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);
  return null;
}

function editorKey(route: WorkspaceRoute) {
  if (route.view !== "Chatbots") return "";
  return route.editId ?? (route.creating ? "new" : "");
}

export function useWorkspaceNavigation() {
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams().toString();
  const currentUrl = search ? `${pathname}?${search}` : pathname;
  // The destination of the last navigate(), shown at once while Next.js
  // finishes the transition, so fast clicks build on the newest step.
  const [pending, setPending] = useState<{ url: string; route: WorkspaceRoute } | null>(
    null,
  );
  const parsed = useMemo(
    () => parseWorkspaceRoute(pathname, search),
    [pathname, search],
  );
  const route = pending && pending.url !== currentUrl ? pending.route : parsed;
  const routeRef = useRef(route);
  const dirtyRef = useRef(false);

  useEffect(() => {
    routeRef.current = route;
  }, [route]);

  const setDirty = useCallback((dirty: boolean) => {
    dirtyRef.current = dirty;
  }, []);

  const navigate: Navigate = useCallback(
    (next, options = {}) => {
      if (
        options.ifCurrentEditor &&
        editorKey(routeRef.current) !== options.ifCurrentEditor
      )
        return false;
      if (!options.withinEditor && dirtyRef.current && !window.confirm(UNSAVED))
        return false;
      if (!options.withinEditor) dirtyRef.current = false;
      const url = workspaceUrl(next);
      const target = parseWorkspaceRoute(...splitUrl(url));
      if (url !== window.location.pathname + window.location.search) {
        const samePage = sharesRendering(splitUrl(url)[0], window.location.pathname);
        if (samePage) {
          // Same rendering (editor step, filters, list ↔ editor): update the
          // address synchronously; Next.js syncs its router with the History API.
          if (options.replace) window.history.replaceState(null, "", url);
          else window.history.pushState(null, "", url);
        } else if (options.replace) router.replace(url, { scroll: false });
        else router.push(url, { scroll: false });
      }
      routeRef.current = target;
      setPending({ url, route: target });
      requestAnimationFrame(() =>
        document.getElementById("workspace-content")?.focus(),
      );
      return true;
    },
    [router],
  );

  useEffect(() => {
    traversalGuard = (target) => {
      const next = parseWorkspaceRoute(target.pathname, target.search);
      const sameEditor =
        editorKey(next) !== "" && editorKey(next) === editorKey(routeRef.current);
      if (sameEditor) return true;
      if (dirtyRef.current && !window.confirm(UNSAVED)) return false;
      dirtyRef.current = false;
      return true;
    };
    // An allowed Back/Forward replaces any pending destination.
    const onPopState = () => setPending(null);
    function onBeforeUnload(event: BeforeUnloadEvent) {
      if (dirtyRef.current) {
        event.preventDefault();
        event.returnValue = "";
      }
    }
    window.addEventListener("popstate", onPopState);
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => {
      traversalGuard = null;
      window.removeEventListener("popstate", onPopState);
      window.removeEventListener("beforeunload", onBeforeUnload);
    };
  }, []);

  return { route, navigate, setDirty };
}

/**
 * True when both paths render the same component tree, so updating the address
 * is enough: the same page, or two /chatbots routes, whose pages are empty and
 * whose layout renders the list and the editor.
 */
function sharesRendering(nextPath: string, currentPath: string): boolean {
  const inChatbots = (path: string) =>
    path === "/chatbots" || path.startsWith("/chatbots/");
  return nextPath === currentPath || (inChatbots(nextPath) && inChatbots(currentPath));
}

function splitUrl(url: string): [string, string] {
  const [path, query = ""] = url.split("?");
  return [path, query];
}
