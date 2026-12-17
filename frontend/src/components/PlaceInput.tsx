import { Check, Loader2, MapPin } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { geocodePlaces } from "../api/client";
import type { Place } from "../api/types";

interface PlaceInputProps {
  label: string;
  placeholder: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
}

const MIN_CHARS = 3;

export function PlaceInput({
  label,
  placeholder,
  value,
  onChange,
}: PlaceInputProps) {
  const inputId = useId();
  const [text, setText] = useState(value?.label ?? "");
  const [results, setResults] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [activeIdx, setActiveIdx] = useState(-1);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (value && value.label !== text) {
      setText(value.label);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  useEffect(() => {
    const trimmed = text.trim();
    if (trimmed.length < MIN_CHARS || (value && trimmed === value.label)) {
      setResults([]);
      setLoading(false);
      if (trimmed.length < MIN_CHARS) setOpen(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    const timer = window.setTimeout(async () => {
      try {
        const items = await geocodePlaces(trimmed);
        if (!cancelled) {
          setResults(items);
          setOpen(true);
          setActiveIdx(items.length > 0 ? 0 : -1);
        }
      } catch {
        if (!cancelled) {
          setResults([]);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }, 300);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [text, value]);

  const selectPlace = (place: Place) => {
    setText(place.label);
    onChange(place);
    setOpen(false);
    setResults([]);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!open || results.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIdx((idx) => (idx + 1) % results.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIdx((idx) => (idx <= 0 ? results.length - 1 : idx - 1));
    } else if (e.key === "Enter" && activeIdx >= 0) {
      e.preventDefault();
      selectPlace(results[activeIdx]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className="flex flex-col gap-1.5" ref={containerRef}>
      <label
        className="text-xs font-semibold tracking-wide text-slate-300 uppercase"
        htmlFor={inputId}
      >
        {label}
      </label>
      <div className="relative">
        <MapPin
          className="pointer-events-none absolute top-1/2 left-2.5 h-4 w-4 -translate-y-1/2 text-slate-400"
          aria-hidden="true"
        />
        <input
          id={inputId}
          type="text"
          className={`w-full rounded-md border bg-[#0f141c] py-2 pr-8 pl-8 text-sm text-slate-100 placeholder-slate-500 transition-colors focus:border-teal-400 focus:outline-none ${
            value ? "border-emerald-500/70" : "border-[#263142]"
          }`}
          placeholder={placeholder}
          value={text}
          autoComplete="off"
          aria-autocomplete="list"
          aria-expanded={open}
          onChange={(e) => {
            setText(e.target.value);
            if (value) onChange(null);
          }}
          onFocus={() => {
            if (results.length > 0 && !value) setOpen(true);
          }}
          onKeyDown={handleKeyDown}
        />
        {loading ? (
          <Loader2
            className="absolute top-1/2 right-2.5 h-4 w-4 -translate-y-1/2 animate-spin text-teal-400"
            aria-hidden="true"
          />
        ) : value ? (
          <Check
            className="absolute top-1/2 right-2.5 h-4 w-4 -translate-y-1/2 text-emerald-400"
            aria-hidden="true"
          />
        ) : null}

        {open && results.length > 0 && (
          <ul
            className="absolute top-[calc(100%+4px)] right-0 left-0 z-30 max-h-56 overflow-y-auto rounded-md border border-[#263142] bg-[#161e29] p-1 shadow-xl"
            role="listbox"
          >
            {results.map((item, idx) => (
              <li
                key={`${item.label}-${item.lat}-${item.lng}`}
                role="option"
                aria-selected={idx === activeIdx}
                className={`cursor-pointer rounded px-2.5 py-2 text-xs transition-colors ${
                  idx === activeIdx
                    ? "bg-teal-500/20 text-teal-200"
                    : "text-slate-200 hover:bg-[#1f2937]"
                }`}
                onMouseDown={(e) => {
                  e.preventDefault();
                  selectPlace(item);
                }}
              >
                {item.label}
              </li>
            ))}
          </ul>
        )}
      </div>
      {text.trim().length > 0 && text.trim().length < MIN_CHARS && !value && (
        <span className="text-[11px] text-slate-400">
          Enter at least {MIN_CHARS} characters to search
        </span>
      )}
    </div>
  );
}
