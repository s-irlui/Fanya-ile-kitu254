import { createContext, useContext, useEffect, useState } from "react";
const Language = createContext(null);
export function LanguageProvider({ children }) {
  const [language, update] = useState(() => {
    try { return localStorage.getItem("fanya-language") === "sw" ? "sw" : "en"; } catch { return "en"; }
  });
  useEffect(() => { document.documentElement.lang = language; }, [language]);
  function setLanguage(value) {
    update(value);
    document.documentElement.lang = value;
    try { localStorage.setItem("fanya-language", value); } catch { /* Storage may be unavailable. */ }
  }
  const t = (en, sw) => language === "sw" ? sw : en;
  return <Language.Provider value={{ language, setLanguage, t }}>{children}</Language.Provider>;
}
export const useLanguage = () => useContext(Language);
