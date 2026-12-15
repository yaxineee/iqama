export function navigate(path) {
  location.hash = `#/${path.replace(/^#?\/?/, "")}`;
}
