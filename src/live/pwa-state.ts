/// <reference types="vite-plugin-pwa/react" />
import { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useRegisterSW } from 'virtual:pwa-register/react';

/** An open app checks for a new release this often, besides on every load. */
const UPDATE_CHECK_MS = 60 * 60 * 1000;

export function usePwaState() {
  const [online, setOnline] = useState(navigator.onLine);
  // The page the tab was showing when a new release took over its service worker.
  const [updatedOn, setUpdatedOn] = useState<string | null>(null);
  useRegisterSW({
    onRegisteredSW: (_url, registration) => {
      if (registration) setInterval(() => void registration.update(), UPDATE_CHECK_MS);
    },
    onNeedReload: () => setUpdatedOn(window.location.pathname),
  });
  // Whether anyone has typed, picked or clicked inside a form on this page; switching apps
  // to look something up must not cost them what they had filled in.
  const { pathname } = useLocation();
  const touched = useRef(false);
  useEffect(() => {
    touched.current = false;
  }, [pathname]);
  useEffect(() => {
    const touch = (event: Event) => {
      if (event.target instanceof Element && event.target.closest('form')) touched.current = true;
    };
    const kinds = ['input', 'change', 'click'];
    for (const kind of kinds) document.addEventListener(kind, touch, true);
    return () => {
      for (const kind of kinds) document.removeEventListener(kind, touch, true);
    };
  }, []);
  // Reload into the new release once the page is being left anyway, or while the tab is in
  // the background with no form in progress.
  useEffect(() => {
    if (updatedOn === null) return;
    const safe = () => pathname !== updatedOn || (document.visibilityState === 'hidden' && !touched.current);
    if (safe()) {
      window.location.reload();
      return;
    }
    const hidden = () => safe() && window.location.reload();
    document.addEventListener('visibilitychange', hidden);
    return () => document.removeEventListener('visibilitychange', hidden);
  }, [updatedOn, pathname]);
  // The connection is external browser state. Installing is left to the browser's own menu.
  useEffect(() => {
    const connection = () => setOnline(navigator.onLine);
    window.addEventListener('online', connection);
    window.addEventListener('offline', connection);
    return () => {
      window.removeEventListener('online', connection);
      window.removeEventListener('offline', connection);
    };
  }, []);

  return { online };
}
