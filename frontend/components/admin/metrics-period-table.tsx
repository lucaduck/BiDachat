import { useState, type ReactNode } from "react";

const PAGE_SIZE = 20;

type Props<T> = {
  caption: string;
  columns: string[];
  points: T[];
  renderRow: (point: T) => ReactNode;
};

export function MetricsPeriodTable<T>({
  caption,
  columns,
  points,
  renderRow,
}: Readonly<Props<T>>) {
  const [page, setPage] = useState(1);
  const pages = Math.ceil(points.length / PAGE_SIZE);
  const currentPage = Math.min(page, Math.max(1, pages));
  const start = (currentPage - 1) * PAGE_SIZE;
  const end = Math.min(start + PAGE_SIZE, points.length);

  return (
    <>
      <div
        className="metrics-table-scroll"
        tabIndex={0}
        role="region"
        aria-label={caption}
      >
        <table>
          <caption>{caption}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column} scope="col">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{points.slice(start, end).map(renderRow)}</tbody>
        </table>
      </div>
      {pages > 1 && (
        <nav className="metrics-pagination" aria-label={`Paginación de ${caption}`}>
          <button
            type="button"
            disabled={currentPage === 1}
            onClick={() => setPage(currentPage - 1)}
          >
            Anterior
          </button>
          <span role="status">
            Periodos {start + 1}–{end} de {points.length}
          </span>
          <button
            type="button"
            disabled={currentPage === pages}
            onClick={() => setPage(currentPage + 1)}
          >
            Siguiente
          </button>
        </nav>
      )}
    </>
  );
}
