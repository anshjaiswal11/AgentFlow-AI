export default function Button({ children, variant = "primary", onClick, className = "" }) {
  const base = "px-4 py-2 rounded-lg text-sm font-medium transition disabled:opacity-50"
  const vars = {
    primary: "bg-indigo-600 text-white hover:bg-indigo-700",
    outline: "border border-gray-300 text-gray-700 hover:bg-gray-100",
    danger: "bg-red-50 text-red-700 border border-red-200 hover:bg-red-100",
  }
  return (
    <button className={`${base} ${vars[variant]} ${className}`} onClick={onClick} disabled={className.includes("loading")}>
      {children}
    </button>
  )
}
