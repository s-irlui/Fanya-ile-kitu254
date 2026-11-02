import { useMemo, useState } from "react";
import {
  Search,
  Download,
  ArrowDownToLine,
  CalendarDays,
} from "lucide-react";

const transactions = [
  {
    id: "TXN-240901",
    supporter: "Brian",
    amount: 500,
    status: "Completed",
    date: "Sep 10, 2026",
    message: "Keep creating 🔥",
  },
  {
    id: "TXN-240902",
    supporter: "Anonymous",
    amount: 250,
    status: "Completed",
    date: "Sep 10, 2026",
    message: "Love the work",
  },
  {
    id: "TXN-240903",
    supporter: "Wanjiku",
    amount: 100,
    status: "Completed",
    date: "Sep 9, 2026",
    message: "Fanya ile kitu!",
  },
  {
    id: "TXN-240904",
    supporter: "Kevin",
    amount: 1000,
    status: "Completed",
    date: "Sep 8, 2026",
    message: "Big support from me",
  },
  {
    id: "TXN-240905",
    supporter: "Anonymous",
    amount: 150,
    status: "Pending",
    date: "Sep 8, 2026",
    message: "More wins",
  },
];

export default function Transactions() {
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
  }, [search, filter]);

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

            <button type="button" className="export-btn">
              <Download size={17} />
              Export
            </button>
          </div>

          <div className="transaction-summary-grid">
            <article>
              <span>Total received</span>
              <strong>KES 24,850</strong>
              <p>All time support</p>
            </article>

            <article>
              <span>This month</span>
              <strong>KES 8,450</strong>
              <p>September 2026</p>
            </article>

            <article>
              <span>Transactions</span>
              <strong>284</strong>
              <p>Across your page</p>
            </article>
          </div>
        </div>
      </section>

      <section className="transactions-content">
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
              {["All", "Completed", "Pending"].map(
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

            <div className="transactions-list">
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

                  <div className="transaction-id">
                    <strong>{transaction.id}</strong>
                    <span>M-Pesa support</span>
                  </div>

                  <div className="transaction-date">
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

                  <strong className="transaction-amount">
                    + KES {transaction.amount}
                  </strong>
                </article>
              ))}
            </div>

            {filteredTransactions.length === 0 && (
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