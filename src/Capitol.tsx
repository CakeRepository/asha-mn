const repeat = (n: number, fn: (i: number) => React.ReactNode) =>
  Array.from({ length: n }, (_, i) => <g key={i}>{fn(i)}</g>);
export function Capitol() {
  return (
    <svg
      aria-hidden="true"
      className="capitol"
      viewBox="0 0 580 300"
      fill="none"
      stroke="currentColor"
      strokeWidth=".95"
      strokeLinejoin="round"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#efca80" stopOpacity=".43" />
          <stop offset="1" stopColor="#efca80" stopOpacity=".02" />
        </linearGradient>
        <pattern
          id="stripes"
          width="3"
          height="3"
          patternUnits="userSpaceOnUse"
        >
          <path d="M1 0v3" opacity=".45" />
        </pattern>
        <g id="pine" fill="#102f45">
          <path d="M0 0l-6 20 4-2-9 18 5-2-9 16 7-3-12 22 9-5-13 21 20-5v10h8V80l18 5-10-19 7 3L8 47l6 3-9-18 6 4-9-19 4 3Z" />
          <path d="M0 7v73m0-15 9 8M0 57l-10 9m10-19 7 7m-7-20-5 7" />
        </g>
        <g id="wing" fill="#113249">
          <path d="M0 247V174h21l14-12h122v85Z" />
          <path d="M0 179h155M0 184h155M0 210h155M0 214h155M0 238h155M21 174h124" />
          {repeat(11, (i) => (
            <g transform={"translate(" + (6 + i * 13) + " 0)"}>
              <path
                fill="url(#stripes)"
                d="M0 204v-13a4 4 0 0 1 8 0v13zM1 234v-14h6v14z"
              />
              <path d="M4 190v14m-5 2H9M-1 218H9" />
            </g>
          ))}
        </g>
      </defs>
      <circle cx="314" cy="185" r="141" fill="url(#sky)" stroke="none" />
      <circle cx="314" cy="185" r="148" opacity=".5" />
      {repeat(59, (i) => (
        <path
          opacity=".32"
          transform={"rotate(" + (i * 3.5 - 101) + " 314 185)"}
          d={"M314 31V" + (i % 3 ? 21 : -6)}
        />
      ))}
      <g opacity=".6">
        <path d="M22 146h86m-51-5h32m-6-4h55m280-29h89m-62-4h49m-26-5h11M101 91h51m-40-6h21M495 158h55" />
        <path d="M114 111q8 0 12 6 4-8 13-9m0 16q6-1 8 4 5-7 9-6m304-55q6-1 10 5 2-6 11-8" />
      </g>
      <use href="#wing" x="103" />
      <use href="#wing" transform="translate(525) scale(-1 1)" />
      <g fill="#113249">
        <path d="M307 75V54h14v21zm-3-21 10-14 10 14zm10-14V24l12 4-12 3" />
        <path d="M310 58v12m4-12v12m4-12v12M303 72h22v5h-22z" />
        <path d="M261 130c3-33 24-48 44-53h18c24 7 41 24 44 53Z" />
        {repeat(11, (i) => (
          <path
            d={
              "M" +
              (305 + i * 1.8) +
              " 77Q" +
              (270 + i * 8.8) +
              " 91 " +
              (263 + i * 10.2) +
              " 130"
            }
          />
        ))}
        <path d="M256 130h116v5H256zM260 135h108v35H260zM255 170h118v5H255z" />
        {repeat(12, (i) => (
          <path
            transform={"translate(" + (262 + i * 8.8) + " 0)"}
            d="M0 138h6v29H0zM2 141v23m2-23v23"
            fill="url(#stripes)"
          />
        ))}
        <path d="M238 247v-67h152v67zM232 180l82-21 82 21v6H232zM252 178l62-15 62 15Z" />
        {repeat(8, (i) => (
          <g transform={"translate(" + (244 + i * 18.6) + " 0)"}>
            <path
              fill="url(#stripes)"
              d="M0 188h10l-2 5 1 39h2v4H-1v-4h2l1-39Z"
            />
            <path d="M1 193h8M1 231h8" />
          </g>
        ))}
        {repeat(5, (i) => (
          <path
            d={
              "M" +
              (236 - i * 4) +
              " " +
              (238 + i * 4) +
              "h" +
              (156 + i * 8) +
              "v4h-" +
              (156 + i * 8) +
              "Z"
            }
          />
        ))}
      </g>
      {repeat(16, (i) => (
        <use
          href="#pine"
          transform={
            "translate(" +
            (i < 8 ? 26 + i * 24 : 416 + (i - 8) * 23) +
            " " +
            (257 - (0.46 + ((i * 13) % 9) / 10) * 90) +
            ") scale(" +
            (0.46 + ((i * 13) % 9) / 10) +
            ")"
          }
        />
      ))}
      <path d="M0 253q90-14 230 4h180q80-9 170-6v50H0" fill="#102f45" />
      {repeat(41, (i) => (
        <path
          opacity=".55"
          d={
            "M" +
            (45 + ((i * 127) % 485)) +
            " " +
            (262 + ((i * 7) % 38)) +
            "h" +
            (((i * 13) % 70) + 12)
          }
        />
      ))}
    </svg>
  );
}
