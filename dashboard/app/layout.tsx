export const metadata = {
  title: "DML Change Impact Agent",
  description: "Live multi-agent DML/DDL change impact & approval dashboard",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
