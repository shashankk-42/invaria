'use client';

import { useMemo, useRef, useState, type MouseEvent } from 'react';
import { Minus, Plus, RotateCcw } from 'lucide-react';

type TopologyDevice = {
  id: string;
  name: string;
  type: string;
  model: string;
  position?: { x: number; y: number };
};

type TopologyLink = {
  id: string;
  kind: string;
  endpoints: string[];
  resolved: boolean;
  endpoint_ports?: [string | null, string | null];
};

type Point = { x: number; y: number };
type PositionedDevice = TopologyDevice & Point;

const NODE_WIDTH = 190;
const NODE_HEIGHT = 76;
const HORIZONTAL_GAP = 230;
const VERTICAL_GAP = 132;
const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

function findOpenPosition(wanted: Point, placed: Point[], width: number, height: number): Point {
  const minX = NODE_WIDTH / 2 + 14;
  const maxX = Math.max(minX, width - NODE_WIDTH / 2 - 14);
  const minY = NODE_HEIGHT / 2 + 18;
  const maxY = Math.max(minY, height - NODE_HEIGHT / 2 - 18);
  const isOpen = (point: Point) => placed.every((other) =>
    Math.abs(point.x - other.x) >= NODE_WIDTH + 26 || Math.abs(point.y - other.y) >= NODE_HEIGHT + 28,
  );
  const origin = { x: clamp(wanted.x, minX, maxX), y: clamp(wanted.y, minY, maxY) };
  if (isOpen(origin)) return origin;

  for (let ring = 1; ring <= Math.max(8, placed.length * 2); ring += 1) {
    const dx = ring * 58;
    const dy = ring * 45;
    const candidates: Point[] = [
      { x: origin.x + dx, y: origin.y }, { x: origin.x - dx, y: origin.y },
      { x: origin.x, y: origin.y + dy }, { x: origin.x, y: origin.y - dy },
      { x: origin.x + dx, y: origin.y + dy }, { x: origin.x - dx, y: origin.y + dy },
      { x: origin.x + dx, y: origin.y - dy }, { x: origin.x - dx, y: origin.y - dy },
    ];
    for (const candidate of candidates) {
      const bounded = { x: clamp(candidate.x, minX, maxX), y: clamp(candidate.y, minY, maxY) };
      if (isOpen(bounded)) return bounded;
    }
  }
  return origin;
}

function makeLayout(devices: TopologyDevice[], links: TopologyLink[]) {
  const columns = Math.min(7, Math.max(3, Math.ceil(Math.sqrt(Math.max(1, devices.length) * 1.5))));
  const rows = Math.max(1, Math.ceil(devices.length / columns));
  const unknownLinks = links.filter((link) =>
    link.endpoints.length !== 2 || !link.endpoints.every((id) => devices.some((device) => device.id === id)),
  );
  const width = Math.max(940, columns * HORIZONTAL_GAP + 50) + (unknownLinks.length ? 170 : 0);
  const height = Math.max(470, rows * VERTICAL_GAP + 55, unknownLinks.length * 88 + 100);
  const positioned: PositionedDevice[] = [];
  const placed: Point[] = [];
  const saved = devices.filter((device) =>
    device.position && Number.isFinite(device.position.x) && Number.isFinite(device.position.y),
  );
  const xs = saved.map((device) => device.position!.x);
  const ys = saved.map((device) => device.position!.y);
  const minSavedX = xs.length ? Math.min(...xs) : 0;
  const maxSavedX = xs.length ? Math.max(...xs) : 0;
  const minSavedY = ys.length ? Math.min(...ys) : 0;
  const maxSavedY = ys.length ? Math.max(...ys) : 0;
  const rangeX = maxSavedX - minSavedX;
  const rangeY = maxSavedY - minSavedY;
  const xFor = (value: number) => rangeX === 0 ? width * 0.42 : 120 + ((value - minSavedX) / rangeX) * Math.max(200, width - 360);
  const yFor = (value: number) => rangeY === 0 ? height * 0.5 : 80 + ((value - minSavedY) / rangeY) * Math.max(160, height - 180);

  devices.forEach((device, index) => {
    const hasPosition = Boolean(device.position && Number.isFinite(device.position.x) && Number.isFinite(device.position.y));
    const wanted = hasPosition
      ? { x: xFor(device.position!.x), y: yFor(device.position!.y) }
      : {
          x: 120 + (index % columns) * HORIZONTAL_GAP,
          y: 95 + Math.floor(index / columns) * VERTICAL_GAP,
        };
    const point = findOpenPosition(wanted, placed, width - (unknownLinks.length ? 170 : 0), height);
    placed.push(point);
    positioned.push({ ...device, ...point });
  });

  const byId = new Map(positioned.map((device) => [device.id, device]));
  const unresolved = links.filter((link) => !byId.has(link.endpoints[0]) || !byId.has(link.endpoints[1]));
  const cables = links.map((link) => {
    const from = byId.get(link.endpoints[0]);
    const to = byId.get(link.endpoints[1]);
    const ghostIndex = unresolved.indexOf(link);
    const ghost = { x: width - 78, y: 80 + Math.max(0, ghostIndex) * 88 };
    return {
      link,
      from,
      to,
      ghost,
      start: from && to ? { x: from.x, y: from.y } : from ? { x: from.x, y: from.y } : to ? { x: to.x, y: to.y } : null,
      end: from && to ? { x: to.x, y: to.y } : from || to ? ghost : null,
      hasUnknownEnd: !from || !to,
    };
  });
  return { width, height, devices: positioned, cables, unknownLinks: unresolved };
}

function displayType(type: string) {
  return type.replace(/-PT$/i, '').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function NetworkTopologyMap({
  devices,
  links,
  onSelectDevice,
}: {
  devices: TopologyDevice[];
  links: TopologyLink[];
  onSelectDevice: (deviceId: string) => void;
}) {
  const viewportRef = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState(1);
  const layout = useMemo(() => makeLayout(devices, links), [devices, links]);
  const positionedById = useMemo(() => new Map(layout.devices.map((device) => [device.id, device])), [layout.devices]);
  const savedPositionCount = devices.filter((device) => device.position).length;
  const fit = () => {
    const available = viewportRef.current?.clientWidth || layout.width;
    setZoom(clamp(available / layout.width, 0.45, 1));
  };
  const handleMapStageClick = (event: MouseEvent<HTMLDivElement>) => {
    const clickedNode = event.target instanceof Element
      ? event.target.closest<HTMLElement>('[data-topology-device]')
      : null;
    if (clickedNode) return;
    const hitNode = document.elementFromPoint(event.clientX, event.clientY)?.closest<HTMLElement>('[data-topology-device]');
    if (hitNode?.dataset.topologyDevice) onSelectDevice(hitNode.dataset.topologyDevice);
  };

  return (
    <section className="topology-map" aria-label="Physical cable topology">
      <header className="topology-map-header">
        <div>
          <span className="topology-kicker">LOGICAL CABLE MAP</span>
          <h3>Physical topology</h3>
          <p>Device positions follow the saved Packet Tracer layout where available; missing positions are placed automatically.</p>
        </div>
        <div className="topology-map-controls" aria-label="Map zoom controls">
          <button type="button" aria-label="Zoom out" onClick={() => setZoom((value) => clamp(value - 0.15, 0.45, 1.4))}><Minus size={15} /></button>
          <span aria-live="polite">{Math.round(zoom * 100)}%</span>
          <button type="button" aria-label="Zoom in" onClick={() => setZoom((value) => clamp(value + 0.15, 0.45, 1.4))}><Plus size={15} /></button>
          <button type="button" onClick={fit}><RotateCcw size={14} /> Fit</button>
        </div>
      </header>

      <div className="topology-legend" aria-label="Cable legend">
        <span><i className="topology-line topology-line-resolved" /> Cable endpoint pair resolved</span>
        <span><i className="topology-line topology-line-unresolved" /> Endpoint unresolved</span>
        <span>{savedPositionCount} of {devices.length} saved positions</span>
      </div>

      {devices.length ? <div className="topology-viewport" ref={viewportRef}>
        <div className="topology-stage" style={{ width: layout.width * zoom, height: layout.height * zoom }} onClick={handleMapStageClick}>
          <div className="topology-stage-inner" style={{ width: layout.width, height: layout.height, transform: `scale(${zoom})` }}>
            <svg className="topology-wires" viewBox={`0 0 ${layout.width} ${layout.height}`} role="img" aria-label={`${links.length} physical cable links between ${devices.length} devices`}>
              {layout.cables.map(({ link, start, end }) => {
                if (!start || !end) return null;
                const curve = (start.x + end.x) / 2;
                const from = positionedById.get(link.endpoints[0]);
                const to = positionedById.get(link.endpoints[1]);
                return <path key={link.id} className={link.resolved && from && to ? 'resolved' : 'unresolved'} d={`M ${start.x} ${start.y} C ${curve} ${start.y}, ${curve} ${end.y}, ${end.x} ${end.y}`} />;
              })}
            </svg>
            {layout.cables.filter(({ hasUnknownEnd }) => hasUnknownEnd).map(({ link, ghost }) => (
              <div key={`unknown-${link.id}`} className="topology-unknown-endpoint" style={{ left: ghost.x, top: ghost.y }}>
                <strong>?</strong><span>Unknown endpoint</span>
              </div>
            ))}
            {layout.devices.map((device) => (
              <button
                type="button"
                key={device.id}
                data-topology-device={device.id}
                className={`topology-device topology-device-${device.type.toLowerCase().replace(/-pt$/i, '').replace(/[^a-z0-9]+/g, '-')}`}
                style={{ left: device.x, top: device.y }}
                onClick={() => onSelectDevice(device.id)}
                title={`Open ${device.name} in the device inventory`}
              >
                <span>{displayType(device.type)}</span>
                <strong>{device.name}</strong>
                {device.model && <small>{device.model}</small>}
              </button>
            ))}
          </div>
        </div>
      </div> : <div className="topology-empty">No devices were extracted from this saved network.</div>}

      <div className="topology-link-list">
        <div className="topology-link-heading">
          <h3>Cable evidence</h3>
          <span className="count">{links.length}</span>
          <small>{links.filter((link) => !link.resolved).length} unresolved</small>
        </div>
        {links.length ? <div className="topology-link-rows" role="list" aria-label="Extracted physical cable links">
          {links.map((link) => {
            const from = positionedById.get(link.endpoints[0]);
            const to = positionedById.get(link.endpoints[1]);
            const ports = link.endpoint_ports || [null, null];
            return <div className="topology-link-row" role="listitem" key={link.id}>
              <span className="topology-link-device" title={from?.name || undefined}>{from?.name || 'Unknown endpoint'}<small>{ports[0] || 'Port not parsed'}</small></span>
              <span className={`topology-link-status ${link.resolved ? 'resolved' : 'unresolved'}`}>{link.resolved ? 'Cable' : 'Unresolved'}</span>
              <span className="topology-link-device" title={to?.name || undefined}>{to?.name || 'Unknown endpoint'}<small>{ports[1] || 'Port not parsed'}</small></span>
            </div>;
          })}
        </div> : <p className="topology-no-links">No physical cable links were extracted.</p>}
      </div>
      <p className="topology-caveat">A cable in the saved model does not prove forwarding, reachability, or an attack path.</p>
    </section>
  );
}
