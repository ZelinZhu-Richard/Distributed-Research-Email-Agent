// Adapted from video-shotcraft assets/lib/PageCam.tsx. Changes: the backdrop is the product's
// linen desk (no cream), and magnification always uses the CSS `zoom` path (Q2: text rasterizes
// at the enlarged size, so it stays sharp).
import { AbsoluteFill, Img, staticFile } from 'remotion';
import { Desk } from './Desk';
import { mix } from './polish';

export type Cam = { cx: number; cy: number; zoom: number; rotX?: number; rotY?: number };

export const lerpCam = (a: Cam, b: Cam, t: number): Cam => ({
  cx: mix(a.cx, b.cx, t),
  cy: mix(a.cy, b.cy, t),
  zoom: mix(a.zoom, b.zoom, t),
  rotX: mix(a.rotX ?? 0, b.rotX ?? 0, t),
  rotY: mix(a.rotY ?? 0, b.rotY ?? 0, t),
});

/** Page-space point → screen point for a camera (flat part of the transform). */
export const toScreen = (cam: Cam, x: number, y: number) => ({
  x: 960 + (x - cam.cx) * cam.zoom,
  y: 540 + (y - cam.cy) * cam.zoom,
});

export const PageCam: React.FC<{
  src: string;
  pageH: number;
  cam: Cam;
  children?: React.ReactNode;
  persp?: number;
}> = ({ src, pageH, cam, children, persp = 1800 }) => {
  const { cx, cy, zoom } = cam;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <Desk />
      <div style={{ position: 'absolute', inset: 0, perspective: `${persp * zoom}px`, perspectiveOrigin: '960px 540px' }}>
        <div
          style={{
            position: 'absolute',
            width: 1920,
            height: pageH,
            zoom,
            transform: `translate(${960 / zoom - cx}px, ${540 / zoom - cy}px) rotateY(${cam.rotY ?? 0}deg) rotateX(${cam.rotX ?? 0}deg)`,
            transformOrigin: `${cx}px ${cy}px`,
            transformStyle: 'preserve-3d',
          }}
        >
          <Img src={staticFile(src)} style={{ position: 'absolute', width: 1920, height: pageH }} />
          {children}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Another capture of the same page, laid over the base inside the camera (state changes). */
export const PageLayer: React.FC<{ src: string; pageH: number; opacity?: number }> = ({ src, pageH, opacity = 1 }) =>
  opacity <= 0 ? null : (
    <Img src={staticFile(src)} style={{ position: 'absolute', left: 0, top: 0, width: 1920, height: pageH, opacity }} />
  );

/** A rectangle of another capture of the same page (page CSS px), optionally wiped left→right. */
export const PageClip: React.FC<{
  src: string;
  pageH: number;
  box: { x: number; y: number; w: number; h: number };
  reveal?: number;
  opacity?: number;
  pad?: number;
}> = ({ src, pageH, box, reveal = 1, opacity = 1, pad = 0 }) => {
  if (reveal <= 0 || opacity <= 0) return null;
  const x = box.x - pad, y = box.y - pad, w = box.w + pad * 2, h = box.h + pad * 2;
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: w * Math.min(1, reveal), height: h, overflow: 'hidden', opacity }}>
      <Img src={staticFile(src)} style={{ position: 'absolute', left: -x, top: -y, width: 1920, height: pageH, maxWidth: 'none' }} />
    </div>
  );
};
