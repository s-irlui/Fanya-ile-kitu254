import { Link } from "react-router-dom";
import { money, useRemote } from "../../api";
import { useLanguage } from "../../Language";
export default function CreatorInsights() {
  const { data, loading, error } = useRemote("/api/me/insights", 10000);
  const { t } = useLanguage();
  const insights = data?.insights;
  const max = Math.max(1, ...(insights?.days || []).map(day => day.earnings));
  return <article className="dashboard-panel creator-insights">
    <div className="dashboard-panel-heading"><div><span>{t("Your page at a glance", "Ukurasa wako kwa muhtasari")}</span><h2>{t("Creator insights", "Takwimu za mbunifu")}</h2></div><Link to="/dashboard/tools">{t("Account & support", "Akaunti na usaidizi")}</Link></div>
    {loading && <p role="status">Loading insights…</p>}{error && <p role="alert">{error}</p>}
    {insights && <><dl className="insight-grid">
      <div><dt>{t("Approx. visits", "Makadirio ya ziara")}</dt><dd>{insights.views}</dd></div>
      <div><dt>{t("Checkout success", "Malipo yaliyofaulu")}</dt><dd>{insights.checkoutConversion}%</dd></div>
      <div><dt>{t("Awaiting confirmation", "Yanasubiri uthibitisho")}</dt><dd>{money(insights.pending)}</dd></div>
      <div><dt>{t("Reserved for payouts", "Yaliyotengwa kutumwa")}</dt><dd>{money(insights.reserved)}</dd></div>
    </dl><p className="tools-muted">Checkout success is confirmed contributions divided by initiated checkouts. Visits are approximate and grouped by network and browser.</p>
    <h3>{t("Recent daily earnings", "Mapato ya hivi karibuni kwa siku")}</h3>
    {!insights.days.length ? <p>Your first confirmed contribution will start your earnings history.</p> :
      <ol className="earnings-chart">{[...insights.days].reverse().map(day => <li key={day.day}><span>{day.day}</span><div><span className="earnings-bar" style={{ width: Math.max(2, day.earnings / max * 100) + "%" }} /></div><strong>{money(day.earnings)}</strong></li>)}</ol>}
    </>}
  </article>;
}
