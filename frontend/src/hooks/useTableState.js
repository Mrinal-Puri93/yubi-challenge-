import { useMemo, useState } from 'react';

/**
 * Reusable client-side search, multi-filter, and pagination hook for DataTable.
 */
export function useTableState(
  items = [],
  { searchFields = [], initialFilters = {}, pageSize = 6 } = {}
) {
  const [search, setSearch] = useState('');
  const [filters, setFilters] = useState(initialFilters);
  const [page, setPage] = useState(1);

  const setFilter = (key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPage(1);
  };

  const handleSearchChange = (value) => {
    setSearch(value);
    setPage(1);
  };

  const reset = () => {
    setSearch('');
    setFilters(initialFilters);
    setPage(1);
  };

  const filteredItems = useMemo(() => {
    const query = search.trim().toLowerCase();

    return items.filter((item) => {
      if (query) {
        const matchesSearch = searchFields.some((field) => {
          const val = item[field];
          return val != null && String(val).toLowerCase().includes(query);
        });
        if (!matchesSearch) return false;
      }

      for (const [key, filterVal] of Object.entries(filters)) {
        if (!filterVal || filterVal === 'all') continue;
        const itemVal = item[key];
        if (String(itemVal).toLowerCase() !== String(filterVal).toLowerCase()) {
          return false;
        }
      }

      return true;
    });
  }, [items, search, searchFields, filters]);

  const totalItems = filteredItems.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  const safePage = Math.min(page, totalPages);

  const paginatedRows = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return filteredItems.slice(start, start + pageSize);
  }, [filteredItems, safePage, pageSize]);

  return {
    search,
    setSearch: handleSearchChange,
    filters,
    setFilter,
    reset,
    page: safePage,
    setPage,
    totalPages,
    totalItems,
    filteredItems,
    paginatedRows,
  };
}
