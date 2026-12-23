const form = document.getElementById("search-form");
const message = document.getElementById("message");
const summary = document.getElementById("summary");
const results = document.getElementById("results");
const notice = document.getElementById("notice");

function showMessage(text) {
  message.textContent = text;
  message.hidden = !text;
}

function selectedLabel(name) {
  const select = form.elements[name];
  return select.options[select.selectedIndex].text;
}

function renderPlaces(items) {
  results.replaceChildren(
    ...items.map((place) => {
      const item = document.createElement("li");
      const name = document.createElement("strong");
      name.textContent = place.name;
      const address = document.createElement("span");
      address.className = "address";
      address.textContent = place.address;
      const reason = document.createElement("p");
      reason.className = place.reason ? "reason" : "reason missing";
      reason.textContent = place.reason || "추천 이유를 불러오지 못했습니다";
      item.append(name, address);
      if (place.nearby_cafes !== null && place.nearby_cafes !== undefined) {
        const cafes = document.createElement("span");
        cafes.className = "cafes";
        cafes.textContent = `주변 카페 ${place.nearby_cafes}곳(500m)`;
        item.append(cafes);
      }
      item.append(reason);
      return item;
    }),
  );
}

async function search() {
  const params = new URLSearchParams(new FormData(form));
  // 조건을 주소에 남겨 같은 검색을 새로 고침이나 링크로 다시 열 수 있게 한다.
  history.replaceState(null, "", `?${params}`);
  results.replaceChildren();
  summary.hidden = true;
  notice.hidden = true;
  showMessage("불러오는 중입니다");

  let data;
  try {
    const response = await fetch(`/api/places?${params}`);
    data = await response.json();
    if (!response.ok) {
      showMessage(data.error || "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.");
      return;
    }
  } catch {
    showMessage("장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.");
    return;
  }

  const keyword = form.elements.keyword.value.trim();
  const condition = `${selectedLabel("region")} ${selectedLabel("kind")}${keyword ? ` '${keyword}'` : ""}`;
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
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  search();
});

// 주소에 조건이 있으면 그 조건으로 바로 찾는다.
const initial = new URLSearchParams(location.search);
if (initial.has("region")) {
  for (const [name, value] of initial) {
    // 말투 단추는 같은 이름의 묶음이라 value 를 넣으면 그 값의 단추가 골라진다.
    if (form.elements[name]) form.elements[name].value = value;
  }
  form.elements.cafe_first.checked = initial.get("cafe_first") === "true";
  search();
}
