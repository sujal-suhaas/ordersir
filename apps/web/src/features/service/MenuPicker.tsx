import { useState } from "react";
import { Plus, Search } from "lucide-react";
import type { Models } from "./orderApi";

export function MenuPicker({
  menu,
  onAdd,
}: {
  menu: Models["MenuItem"][];
  onAdd: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const matches = menu.filter(
    (item) =>
      item.available &&
      [item.name, ...item.aliases, ...Object.values(item.names)].some((name) =>
        name?.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()),
      ),
  );
  return (
    <section className="menu-picker">
      <label>
        <Search size={17} aria-hidden="true" />
        Search menu
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Dish name"
        />
      </label>
      {matches.length ? (
        <ul>
          {matches.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                aria-label={"Add " + item.name}
                onClick={() => onAdd(item.id)}
              >
                <span>
                  {item.name}
                  <small>{item.category}</small>
                </span>
                <Plus size={18} />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p>No available dishes match your search.</p>
      )}
    </section>
  );
}
