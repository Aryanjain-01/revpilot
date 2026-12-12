export function FinancialYearPicker({ year, years, onChange }: { year: number; years: number[]; onChange: (value: number) => void }) {
  return <select disabled={!years.length} aria-label="Financial year (April to March)" title="Financial year (April to March)" value={year} onChange={e => onChange(Number(e.target.value))}>
    {years.map(value => <option key={value} value={value}>FY {value}–{String(value + 1).slice(-2)}</option>)}
  </select>
}
