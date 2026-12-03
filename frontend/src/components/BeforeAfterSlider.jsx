import React, { useState, useRef, useEffect } from 'react';
import { ChevronsLeftRight } from 'lucide-react';

export default function BeforeAfterSlider({ beforeImage, afterImage, afterLabel = "Same room — renovated" }) {
  const [sliderPosition, setSliderPosition] = useState(50);
  const [isDragging, setIsDragging] = useState(false);
  const [afterFailed, setAfterFailed] = useState(false);
  // Match the frame to the photo's real aspect ratio so the WHOLE image is shown with no
  // crop AND no black letterbox bars (a portrait balcony no longer sits in a wide black box).
  const [aspect, setAspect] = useState(4 / 3);
  const containerRef = useRef(null);

  // If afterImage looks present (truthy URL/data-URL) but is actually broken/empty/
  // 404, an <img> just renders nothing -- which against this component's dark
  // background looked exactly like a solid black box instead of a clear failure
  // state. Detect that and fall back to showing the original photo instead, same
  // as when afterImage was never provided at all.
  useEffect(() => {
    setAfterFailed(false);
  }, [afterImage]);
  const effectiveAfterImage = afterFailed ? beforeImage : afterImage;

  const handleMove = (clientX) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const x = clientX - rect.left;
    const position = Math.max(0, Math.min(100, (x / rect.width) * 100));
    setSliderPosition(position);
  };

  const handleMouseMove = (e) => {
    if (!isDragging) return;
    handleMove(e.clientX);
  };

  const handleTouchMove = (e) => {
    if (!isDragging) return;
    if (e.touches && e.touches[0]) {
      handleMove(e.touches[0].clientX);
    }
  };

  useEffect(() => {
    const handleMouseUp = () => setIsDragging(false);
    if (isDragging) {
      window.addEventListener('mouseup', handleMouseUp);
      window.addEventListener('touchend', handleMouseUp);
    }
    return () => {
      window.removeEventListener('mouseup', handleMouseUp);
      window.removeEventListener('touchend', handleMouseUp);
    };
  }, [isDragging]);

  return (
    <div
      ref={containerRef}
      style={{ aspectRatio: aspect, maxHeight: '78vh', margin: '0 auto' }}
      className="relative w-full rounded-2xl overflow-hidden shadow-2xl border border-gray-100 dark:border-zinc-800 select-none cursor-ew-resize bg-gray-100 dark:bg-zinc-900"
      onMouseMove={handleMouseMove}
      onTouchMove={handleTouchMove}
      onMouseDown={(e) => {
        setIsDragging(true);
        handleMove(e.clientX);
      }}
      onTouchStart={(e) => {
        setIsDragging(true);
        if (e.touches && e.touches[0]) {
          handleMove(e.touches[0].clientX);
        }
      }}
    >
      {/* Before Image */}
      <img
        src={beforeImage}
        alt="Before"
        className="absolute top-0 left-0 w-full h-full object-contain"
        onLoad={(e) => {
          const { naturalWidth: w, naturalHeight: h } = e.target;
          if (w && h) setAspect(w / h);
        }}
      />
      
      {/* Root-level labels so they never get clipped */}
      <div className="absolute top-4 left-4 bg-black/75 backdrop-blur-md text-white text-xs px-3 py-1.5 rounded-full font-bold uppercase tracking-wider border border-white/20 z-10 shadow-lg">
        Before (Original)
      </div>
      <div className="absolute top-4 right-4 bg-blue-600/90 backdrop-blur-md text-white text-xs px-3 py-1.5 rounded-full font-bold uppercase tracking-wider border border-blue-400/40 z-10 shadow-lg">
        {afterFailed ? "Render failed — showing original" : afterLabel}
      </div>

      {/* After Image (Clipped to right side of the slider) */}
      <div 
        className="absolute top-0 left-0 w-full h-full overflow-hidden pointer-events-none"
        style={{ clipPath: `polygon(${sliderPosition}% 0, 100% 0, 100% 100%, ${sliderPosition}% 100%)` }}
      >
        <img
          src={effectiveAfterImage}
          alt="After"
          className="absolute top-0 left-0 w-full h-full object-contain"
          onError={() => setAfterFailed(true)}
        />
      </div>

      {/* Divider Bar */}
      <div 
        className="absolute top-0 bottom-0 w-1 bg-white cursor-ew-resize z-20 shadow-xl"
        style={{ left: `${sliderPosition}%`, transform: 'translateX(-50%)' }}
      >
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-10 h-10 bg-white dark:bg-zinc-900 text-blue-600 dark:text-blue-400 rounded-full border border-gray-200 dark:border-zinc-700 flex items-center justify-center shadow-2xl transition-transform hover:scale-110">
          <ChevronsLeftRight className="w-5 h-5" />
        </div>
      </div>
    </div>
  );
}
