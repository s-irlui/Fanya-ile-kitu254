import { money, useRemote } from "../api";
import { useMemo, useState } from "react";
import {
  Search,
  Download,
  ArrowDownToLine,
  CalendarDays,
} from "lucide-react";

export default function Transactions() {
  const { data, error, loading, refreshError } = useRemote("/api/me", 5000);
  const transactions = useMemo(() => (data?.tips || []).map(t => ({ ...t, supporter: t.supporterName,
    status: t.status === "paid" ? "Completed" : t.status === "pending" ? "Pending" : t.status === "review" ? "Review" : "Failed",
    date: new Date(t.createdAt).toLocaleDateString("en-KE") })), [data]);
  const thisMonth = (data?.tips || []).filter(t => t.status === "paid" &&
    new Date(t.createdAt).getMonth() === new Date().getMonth() &&
    new Date(t.createdAt).getFullYear() === new Date().getFullYear()).reduce((sum,t) => sum+t.amount,0);
  function exportCsv() {
    const cell = value => '"' + String(value ?? "").replace(/^[\s]*[=+@-]/, "'$&").replaceAll('"', '""') + '"';
    const rows = [["ID","Supporter","Amount (KES)","Status","Date","Message"], ...transactions.map(t => [t.id,t.supporter,t.amount,t.status,t.date,t.message])];
    const url = URL.createObjectURL(new Blob([rows.map(r => r.map(cell).join(",")).join("\r\n")], { type:"text/csv;charset=utf-8" }));
    const a = document.createElement("a"); a.href=url; a.download="fanya254-transactions.csv"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("All");

  const filteredTransactions = useMemo(() => {
    return transactions.filter((transaction) => {
      const matchesSearch =
        transaction.supporter
          .toLowerCase()
          .includes(search.toLowerCase()) ||
        transaction.id
          .toLowerCase()
          .includes(search.toLowerCase());

      const matchesFilter =
        filter === "All" || transaction.status === filter;

      return matchesSearch && matchesFilter;
    });
  }, [search, filter, transactions]);

  return (
    <main className="transactions-page">
      <section className="transactions-hero">
        <div className="dashboard-container">
          <div className="transactions-heading">
            <div>
              <span>Creator dashboard</span>
              <h1>Transactions</h1>
              <p>
                See every contribution your community has sent you.
              </p>
            </div>

            <button type="button" className="export-btn" onClick={exportCsv} disabled={loading || !!error}>
              <Download size={17} />
              Export
            </button>
          </div>

          <div className="transaction-summary-grid">
            <article>
              <span>Total received</span>
              <strong>{money(data?.stats.total)}</strong>
              <p>All time support</p>
            </article>

            <article>
              <span>This month</span>
              <strong>{money(thisMonth)}</strong>
              <p>{new Date().toLocaleDateString("en-KE", { month:"long", year:"numeric" })}</p>
            </article>

            <article>
              <span>Transactions</span>
              <strong>{transactions.length}</strong>
              <p>Across your page</p>
            </article>
          </div>
        </div>
      </section>

      {refreshError && <p className="tools-notice" role="status">Updates are temporarily interrupted. Showing your last confirmed transactions; retrying automatically.</p>}<section className="transactions-content">
        <div className="dashboard-container">
          <div className="transactions-toolbar">
            <div className="transactions-search">
              <Search size={18} />

              <input
                type="text"
                placeholder="Search supporter or transaction ID"
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)
                }
              />
            </div>

            <div className="transactions-filters">
              {["All", "Completed", "Pending", "Failed", "Review"].map(
                (status) => (
                  <button
                    key={status}
                    type="button"
                    className={
                      filter === status ? "active" : ""
                    }
                    onClick={() => setFilter(status)}
                  >
                    {status}
                  </button>
                )
              )}
            </div>
          </div>

          <div className="transactions-card">
            <div className="transactions-table-head">
              <span>Supporter</span>
              <span>Transaction</span>
              <span>Date</span>
              <span>Status</span>
              <span>Amount</span>
            </div>

            <div className="transactions-list">{(error || loading) && <p role={error ? "alert" : "status"}>{error || "Loading transactions…"}</p>}
               {filteredTransactions.map((transaction) => (
                <article
                  className="transaction-row"
                  key={transaction.id}
                >
                  <div className="transaction-supporter">
                    <div className="transaction-avatar">
                      {transaction.supporter.charAt(0)}
                    </div>

                    <div>
                      <strong>
                        {transaction.supporter}
                      </strong>
                      <span>{transaction.message}</span>
                    </div>
                  </div>

                  <div className="transaction-id" data-label="Transaction">
                    <strong>{transaction.id}</strong>
                    <span>M-Pesa support</span>
                  </div>

                  <div className="transaction-date" data-label="Date">
                    <CalendarDays size={15} />
                    {transaction.date}
                  </div>

                  <div>
                    <span
                      className={`transaction-status ${transaction.status.toLowerCase()}`}
                    >
                      {transaction.status}
                    </span>
                  </div>

                  <strong className="transaction-amount" data-label="Amount">
                    + KES {transaction.amount}
                  </strong>
                </article>
              ))}
            </div>

            {!loading && !error && filteredTransactions.length === 0 && (
              <div className="transactions-empty">
                <ArrowDownToLine size={26} />
                <h3>No transactions found</h3>
                <p>Try another search or filter.</p>
              </div>
            )}
          </div>
        </div>
      </section>
    </main>
  );
}