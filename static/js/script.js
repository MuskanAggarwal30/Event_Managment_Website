console.log("Website Loaded");
function searchEvents() {
    let input = document.getElementById("searchInput").value.toLowerCase();
    let cards = document.getElementsByClassName("card");

    for (let i = 0; i < cards.length; i++) {
        let title = cards[i].querySelector(".event-name").innerText.toLowerCase();

        if (title.includes(input)) {
            cards[i].style.display = "block";
        } else {
            cards[i].style.display = "none";
        }
    }
}
function filterEvents() {
    let category = document.getElementById("categoryFilter").value.toLowerCase();
    let date = document.getElementById("dateFilter").value;
    let cards = document.getElementsByClassName("card");
    for (let i = 0; i < cards.length; i++) {
        let cardCategory = cards[i].getAttribute("data-category").toLowerCase();
        let cardDate = cards[i].getAttribute("data-date");
        let show = true;
        if (category && cardCategory !== category) {
            show = false;
        }
        if (date && cardDate !== date) {
            show = false;
        }
        cards[i].style.display = show ? "block" : "none";
    }
}