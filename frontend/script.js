const form = document.getElementById("search-form");
const button = form.querySelector("button");
const message = document.getElementById("message");
const summary = document.getElementById("summary");
const notice = document.getElementById("notice");
const results = document.getElementById("results");

const PLACE_ERROR = "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.";
const MISSING_REASON = "추천 이유를 불러오지 못했습니다";
let latestSearch = 0; // 늦게 온 앞 검색의 응답이 뒤 검색 결과를 덮지 않게 한다

function showMessage(text) {
  message.textContent = text;
  message.hidden = !text;
}

function selectedLabel(name) {
  const select = form.elements[name];
  return select.options[select.selectedIndex].text;
}

function renderPlaces(items) {
  // 모두 실패했으면 목록 위 안내 하나로 충분해서 장소마다 같은 문구를 붙이지 않는다.
  const someReasons = items.some((place) => place.reason);
  results.replaceChildren(
    ...items.map((place) => {
      const item = document.createElement("li");
      const name = document.createElement("strong");
      name.textContent = place.name;
      const address = document.createElement("span");
      address.className = "address";
      address.textContent = place.address;
      item.append(name, address);
      if (place.nearby_cafes !== null && place.nearby_cafes !== undefined) {
        const cafes = document.createElement("span");
        cafes.className = "cafes";
        cafes.textContent = `주변 카페 ${place.nearby_cafes}곳(500m)`;
        item.append(cafes);
      }
      if (place.reason || someReasons) {
        const reason = document.createElement("p");
        reason.className = place.reason ? "reason" : "reason missing";
        reason.textContent = place.reason || MISSING_REASON;
        item.append(reason);
      }
      return item;
    }),
  );
}

async function search() {
  const searchId = ++latestSearch;
  const params = new URLSearchParams(new FormData(form));
  // 응답을 기다리는 사이 조건을 바꿔도 제목이 요청한 조건과 맞게, 보내기 전에 정한다.
  const keyword = form.elements.keyword.value.trim();
  const condition = `${selectedLabel("region")} ${selectedLabel("kind")}${keyword ? ` '${keyword}'` : ""}`;
  // 조건을 주소에 남겨 같은 검색을 새로 고침이나 링크로 다시 열 수 있게 한다.
  history.replaceState(null, "", `?${params}`);
  results.replaceChildren();
  summary.hidden = true;
  notice.hidden = true;
  showMessage("불러오는 중입니다");
  button.disabled = true;

  try {
    const response = await fetch(`/api/places?${params}`);
    const data = await response.json();
    if (searchId !== latestSearch) return;
    if (!response.ok) {
      showMessage(data.error || PLACE_ERROR);
      return;
    }
    if (data.items.length === 0) {
      showMessage(`${condition}에 맞는 장소가 없습니다. 다른 조건을 선택해 보세요.`);
      return;
    }
    showMessage("");
    summary.textContent = `${condition} ${data.total}곳 가운데 ${data.items.length}곳`;
    summary.hidden = false;
    notice.textContent = data.notice || "";
    notice.hidden = !data.notice;
    renderPlaces(data.items);
  } catch {
    if (searchId === latestSearch) showMessage(PLACE_ERROR);
  } finally {
    if (searchId === latestSearch) button.disabled = false;
  }
}

function fillSelect(name, choices) {
  form.elements[name].replaceChildren(
    ...choices.map(({ code, name: label }) => new Option(label, code)),
  );
}

async function start() {
  // 지역 · 장소 종류 목록은 서버가 검사하는 표를 그대로 받아 채운다.
  try {
    const response = await fetch("/api/options");
    const choices = await response.json();
    fillSelect("region", choices.regions);
    fillSelect("kind", choices.kinds);
  } catch {
    showMessage(PLACE_ERROR);
    return;
  }
  // 주소에 조건이 있으면 그 조건으로 바로 찾는다.
  const initial = new URLSearchParams(location.search);
  if (!initial.has("region")) return;
  for (const name of ["region", "kind", "keyword", "tone"]) {
    // 말투 단추는 같은 이름의 묶음이라 value 를 넣으면 그 값의 단추가 골라진다.
    if (initial.has(name)) form.elements[name].value = initial.get(name);
  }
  form.elements.cafe_first.checked = initial.get("cafe_first") === "true";
  search();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  search();
});

start();
