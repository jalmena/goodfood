import { Navigate, NavLink, Route, Routes } from "react-router";
import { DishPage } from "../features/dish/DishPage";
import { MenuPage } from "../features/menu/MenuPage";
import { PantryPage } from "../features/pantry/PantryPage";
import { ReviewPage } from "../features/pantry/ReviewPage";
import { DinerPage } from "../features/settings/DinerPage";
import { PlacesPage } from "../features/settings/PlacesPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { ShoppingPage } from "../features/shopping/ShoppingPage";
import { WeekPage } from "../features/week/WeekPage";
import { es } from "../lib/strings";

const tabs = [
  { to: "/", label: es.tabs.menu },
  { to: "/pantry", label: es.tabs.pantry },
  { to: "/shopping", label: es.tabs.shopping },
  { to: "/week", label: es.tabs.week },
];

/** Every screen behind the door, and the four tabs at the foot of all of them. */
export function Shell() {
  return (
    <div className="app">
      <Routes>
        <Route path="/" element={<MenuPage />} />
        <Route path="/dishes/:id" element={<DishPage />} />
        <Route path="/pantry" element={<PantryPage />} />
        <Route path="/pantry/review" element={<ReviewPage />} />
        <Route path="/shopping" element={<ShoppingPage />} />
        <Route path="/week" element={<WeekPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/settings/diners/:id" element={<DinerPage />} />
        <Route path="/settings/places" element={<PlacesPage />} />
        {/* An address nothing answers to, an old bookmark among them, leads home. */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <nav className="tabs" aria-label={es.tabs.label}>
        {tabs.map((tab) => (
          <NavLink key={tab.to} to={tab.to} end={tab.to === "/"} className="tab">
            {tab.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
