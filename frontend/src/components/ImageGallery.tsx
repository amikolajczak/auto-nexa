import { useState } from "react";
import type { ListingImage } from "../api/client";
import { useI18n } from "../i18n";

type Props = {
  images: ListingImage[];
  alt?: string;
};

export default function ImageGallery({ images, alt = "" }: Props) {
  const { t } = useI18n();
  const sorted = [...images].sort((a, b) => {
    if (a.is_primary !== b.is_primary) return a.is_primary ? -1 : 1;
    return a.sort_order - b.sort_order;
  });
  const [index, setIndex] = useState(0);
  // Back to the first photo when the images change (adjusted during render, not in an effect).
  const [shownImages, setShownImages] = useState(images);
  if (images !== shownImages) {
    setShownImages(images);
    setIndex(0);
  }

  if (sorted.length === 0) {
    return (
      <div className="flex aspect-[16/10] items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50 text-slate-400">
        {t("common.noPhotos")}
      </div>
    );
  }

  const current = sorted[Math.min(index, sorted.length - 1)];
  const canPrev = sorted.length > 1;
  const canNext = sorted.length > 1;

  function go(delta: number) {
    setIndex((i) => (i + delta + sorted.length) % sorted.length);
  }

  return (
    <div className="space-y-2">
      <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-slate-100">
        <img src={current.url} alt={alt} className="aspect-[16/10] w-full object-cover" />
        {sorted.length > 1 && (
          <>
            <button
              type="button"
              aria-label={t("gallery.prev")}
              onClick={() => go(-1)}
              disabled={!canPrev}
              className="absolute left-2 top-1/2 -translate-y-1/2 rounded-full bg-ink/70 px-3 py-2 text-sm text-white hover:bg-ink/90"
            >
              ‹
            </button>
            <button
              type="button"
              aria-label={t("gallery.next")}
              onClick={() => go(1)}
              disabled={!canNext}
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-ink/70 px-3 py-2 text-sm text-white hover:bg-ink/90"
            >
              ›
            </button>
            <span className="absolute bottom-2 right-2 rounded bg-ink/70 px-2 py-0.5 text-xs text-white">
              {index + 1} / {sorted.length}
            </span>
          </>
        )}
      </div>
      {sorted.length > 1 && (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {sorted.map((img, i) => (
            <button
              key={img.id}
              type="button"
              onClick={() => setIndex(i)}
              className={`h-16 w-20 shrink-0 overflow-hidden rounded-lg border-2 ${
                i === index ? "border-accent" : "border-transparent opacity-80 hover:opacity-100"
              }`}
            >
              <img src={img.url} alt="" className="h-full w-full object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
