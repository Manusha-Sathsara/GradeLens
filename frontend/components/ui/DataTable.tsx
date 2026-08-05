"use client";

import { useId } from "react";
import { ArrowDown, ArrowUp } from "lucide-react";
import { cn } from "@/lib/utils";

export interface TableColumn<T> {
  key: string;
  header: string;
  align?: "left" | "right" | "center";
  sortable?: boolean;
  className?: string;
  render: (row: T, index: number) => React.ReactNode;
}

interface DataTableProps<T> {
  columns: TableColumn<T>[];
  data: T[];
  rowKey: (row: T, index: number) => string | number;
  caption: string;
  emptyMessage?: string;
  sortKey?: string;
  sortOrder?: "asc" | "desc";
  onSort?: (key: string) => void;
  onRowClick?: (row: T) => void;
  selectedKey?: string | number | null;
  responsiveStack?: boolean;
  maxHeightClass?: string;
  className?: string;
}

export function DataTable<T>({
  columns,
  data,
  rowKey,
  caption,
  emptyMessage = "No records available.",
  sortKey,
  sortOrder = "asc",
  onSort,
  onRowClick,
  selectedKey,
  responsiveStack = true,
  maxHeightClass = "max-h-[560px]",
  className,
}: DataTableProps<T>) {
  const captionId = useId();

  return (
    <div
      tabIndex={0}
      role="region"
      aria-labelledby={captionId}
      className={cn("table-wrapper", maxHeightClass, className)}
    >
      <table
        className="ledger-table"
        data-responsive={responsiveStack ? "stack" : undefined}
      >
        <caption id={captionId} className="sr-only">
          {caption}
        </caption>
        <thead>
          <tr>
            {columns.map((col) => {
              const isSorted = sortKey === col.key;
              return (
                <th
                  key={col.key}
                  scope="col"
                  className={cn(
                    col.align === "right" && "text-right",
                    col.align === "center" && "text-center",
                    col.className
                  )}
                >
                  {col.sortable && onSort ? (
                    <button
                      type="button"
                      onClick={() => onSort(col.key)}
                      className={cn(
                        "inline-flex items-center gap-1.5 font-medium text-ink-secondary hover:text-ink-primary transition-colors",
                        col.align === "right" && "flex-row-reverse"
                      )}
                    >
                      <span>{col.header}</span>
                      {isSorted ? (
                        sortOrder === "asc" ? (
                          <ArrowUp className="h-3.5 w-3.5" strokeWidth={1.5} />
                        ) : (
                          <ArrowDown className="h-3.5 w-3.5" strokeWidth={1.5} />
                        )
                      ) : null}
                    </button>
                  ) : (
                    col.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {data.length === 0 ? (
            <tr>
              <td
                colSpan={columns.length}
                className="py-10 text-center text-sm text-ink-muted"
              >
                {emptyMessage}
              </td>
            </tr>
          ) : (
            data.map((row, idx) => {
              const key = rowKey(row, idx);
              const isSelected =
                selectedKey !== undefined &&
                selectedKey !== null &&
                selectedKey === key;

              return (
                <tr
                  key={key}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={cn(
                    onRowClick && "cursor-pointer",
                    isSelected && "bg-accent-subtle"
                  )}
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      data-label={col.header}
                      className={cn(
                        col.align === "right" && "text-right",
                        col.align === "center" && "text-center",
                        col.className
                      )}
                    >
                      {col.render(row, idx)}
                    </td>
                  ))}
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}
