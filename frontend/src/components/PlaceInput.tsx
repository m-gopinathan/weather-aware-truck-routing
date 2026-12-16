import { useEffect, useId, useRef, useState } from "react";
import { geocodePlaces } from "../api/client";
import type { Place } from "../api/types";

interface PlaceInputProps {
  label: string;
  placeholder: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
}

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
    if (!trimmed || (value && trimmed === value.label)) {
      setResults([]);
      setLoading(false);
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
    <div className="field" ref={containerRef}>
      <label className="field-label" htmlFor={inputId}>
        {label}
      </label>
      <div className="autocomplete-wrap">
        <input
          id={inputId}
          type="text"
          className={`text-input ${value ? "input-valid" : ""}`}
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
        {loading && <span className="input-spinner" aria-hidden="true" />}
        {open && results.length > 0 && (
          <ul className="autocomplete-list" role="listbox">
            {results.map((item, idx) => (
              <li
                key={`${item.label}-${item.lat}-${item.lng}`}
                role="option"
                aria-selected={idx === activeIdx}
                className={`autocomplete-item ${idx === activeIdx ? "active" : ""}`}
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
    </div>
  );
}
