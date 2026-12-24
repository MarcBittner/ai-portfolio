import { NavLink, Route, Routes } from "react-router-dom";
import { Components } from "../pages/Components";
import { Dealer } from "../pages/Dealer";
import { DefectLab } from "../pages/DefectLab";
import { Shopper } from "../pages/Shopper";

export function App() {
  return (
    <>
      <nav>
        <strong>Car Price Check</strong>
        <NavLink to="/" end>Shopper</NavLink>
        <NavLink to="/dealer">Dealer desk</NavLink>
        <NavLink to="/defect">Defect replay</NavLink>
        <NavLink to="/components">Components</NavLink>
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<Shopper />} />
          <Route path="/dealer" element={<Dealer />} />
          <Route path="/defect" element={<DefectLab />} />
          <Route path="/components" element={<Components />} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
      <footer>All vehicles, dealers, programs and prices are invented.</footer>
    </>
  );
}
