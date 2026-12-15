"use client";

import React, { useEffect, useRef, useState } from "react";
import { useTheme } from "@/lib/theme";

export function HelpDeskLogo({ size = 38 }: { size?: number }) {
  return (
    <div
      style={{ width: size, height: size }}
      className="relative shrink-0 rounded-xl bg-gradient-to-br from-blue-600 via-indigo-600 to-cyan-500 p-[1.5px] shadow-md shadow-blue-500/20 transition-transform duration-300 hover:scale-105"
    >
      <div className="w-full h-full rounded-[10px] bg-slate-950/90 flex items-center justify-center">
        <svg viewBox="0 0 36 36" className="w-6 h-6" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="hdGrad" x1="4" y1="4" x2="32" y2="32" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#60A5FA" />
              <stop offset="55%" stopColor="#A78BFA" />
              <stop offset="100%" stopColor="#22D3EE" />
            </linearGradient>
          </defs>
          <path
            d="M18 3L30 9.5V18.5C30 25.2 24.8 30.8 18 33C11.2 30.8 6 25.2 6 18.5V9.5L18 3Z"
            stroke="url(#hdGrad)"
            strokeWidth="2.2"
            fill="rgba(59,130,246,0.14)"
          />
          <path
            d="M13 13.5V22.5M23 13.5V22.5M13 18H23"
            stroke="#F8FAFC"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <circle cx="18" cy="10.5" r="1.6" fill="#22D3EE" />
        </svg>
      </div>
    </div>
  );
}

export function AmbientBackdrop() {
  const { theme, seasonalEnabled, reducedMotion, tabHidden } = useTheme();

  return (
    <div className="fixed inset-0 pointer-events-none overflow-hidden -z-10" aria-hidden="true">
      {theme === "aurora" && (
        <>
          <div className="aurora-blob absolute -top-28 -left-24 w-[36rem] h-[36rem] rounded-full bg-blue-600/20 blur-[110px]" />
          <div className="aurora-blob absolute top-1/3 -right-24 w-[32rem] h-[32rem] rounded-full bg-violet-600/18 blur-[110px]" />
          <div className="aurora-blob absolute -bottom-32 left-1/3 w-[30rem] h-[30rem] rounded-full bg-cyan-500/15 blur-[110px]" />
        </>
      )}
      {theme === "dark" && (
        <>
          <div className="absolute -top-24 right-1/4 w-[28rem] h-[28rem] rounded-full bg-indigo-900/20 blur-[120px]" />
          <div className="absolute bottom-0 left-1/4 w-[24rem] h-[24rem] rounded-full bg-cyan-950/30 blur-[120px]" />
        </>
      )}
      {theme === "light" && (
        <>
          <div className="absolute -top-32 -right-20 w-[30rem] h-[30rem] rounded-full bg-blue-200/45 blur-[100px]" />
          <div className="absolute bottom-0 -left-20 w-[26rem] h-[26rem] rounded-full bg-indigo-200/35 blur-[100px]" />
        </>
      )}
      {theme === "christmas" && (
        <>
          <div className="absolute inset-0 bg-gradient-to-b from-sky-100/80 via-blue-50/70 to-white" />
          <div className="aurora-blob absolute -top-24 left-1/4 w-[34rem] h-[28rem] rounded-full bg-sky-300/35 blur-[100px]" />
          <div className="aurora-blob absolute bottom-0 right-1/4 w-[30rem] h-[26rem] rounded-full bg-blue-200/35 blur-[100px]" />
        </>
      )}
      {theme === "christmas" && seasonalEnabled && !reducedMotion && !tabHidden && <SnowfallCanvas />}
    </div>
  );
}

function SnowfallCanvas() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    const resize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener("resize", resize);

    // Lightweight cap: 42 snow particles
    const count = 42;
    const flakes = Array.from({ length: count }, () => ({
      x: Math.random() * window.innerWidth,
      y: Math.random() * window.innerHeight,
      r: 1.2 + Math.random() * 2.4,
      vy: 0.45 + Math.random() * 0.85,
      vx: -0.25 + Math.random() * 0.5,
      alpha: 0.35 + Math.random() * 0.5,
    }));

    const render = () => {
      if (!document.hidden) {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        for (const f of flakes) {
          f.y += f.vy;
          f.x += f.vx;
          if (f.y > canvas.height + 6) {
            f.y = -6;
            f.x = Math.random() * canvas.width;
          }
          if (f.x > canvas.width + 6) f.x = -6;
          if (f.x < -6) f.x = canvas.width + 6;
          ctx.beginPath();
          ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(255, 255, 255, ${f.alpha})`;
          ctx.fill();
        }
      }
      rafId = requestAnimationFrame(render);
    };
    rafId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return <canvas ref={canvasRef} className="fixed inset-0 w-full h-full pointer-events-none" />;
}

export function TiltCard({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const { theme, seasonalEnabled, reducedMotion } = useTheme();
  const [transform, setTransform] = useState("");
  const [canTilt, setCanTilt] = useState(false);

  useEffect(() => {
    setCanTilt(window.matchMedia("(hover: hover) and (pointer: fine)").matches && !reducedMotion);
  }, [reducedMotion]);

  const handleMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!canTilt) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    setTransform(`perspective(900px) rotateX(${(-y * 4).toFixed(2)}deg) rotateY(${(x * 4).toFixed(2)}deg)`);
  };

  const frostClass = theme === "christmas" && seasonalEnabled ? "frost-edge" : "";

  return (
    <div
      onMouseMove={handleMove}
      onMouseLeave={() => setTransform("")}
      style={{ transform: transform || undefined }}
      className={`transition-transform duration-200 ease-out ${frostClass} ${className}`}
    >
      {children}
    </div>
  );
}
