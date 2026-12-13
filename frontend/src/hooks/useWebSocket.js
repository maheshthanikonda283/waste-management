import { useEffect, useRef, useState } from "react";

export function useLiveWebSocket(onEvent) {
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState(null);
  const callbackRef = useRef(onEvent);
  callbackRef.current = onEvent;

  useEffect(() => {
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const defaultUrl = `${protocol}://${window.location.host}/ws/live`;
    const wsUrl = import.meta.env.VITE_WS_URL || defaultUrl;

    let ws;
    let timer;
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      try {
        ws = new WebSocket(wsUrl);
        ws.onopen = () => setConnected(true);
        ws.onclose = () => {
          setConnected(false);
          if (!unmounted) timer = setTimeout(connect, 4000);
        };
        ws.onerror = () => setConnected(false);
        ws.onmessage = (msg) => {
          try {
            const parsed = JSON.parse(msg.data);
            setLastEvent(parsed);
            if (callbackRef.current) callbackRef.current(parsed);
          } catch {
            // ignore non-json
          }
        };
      } catch {
        setConnected(false);
      }
    };

    connect();
    return () => {
      unmounted = true;
      clearTimeout(timer);
      if (ws) ws.close();
    };
  }, []);

  return { connected, lastEvent };
}
