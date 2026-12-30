(function () {
  "use strict";

  var questions = [
    {
      id: "sitting_style",
      title: "How do you usually sit?",
      help: "Choose the position you spend the most time in.",
      options: ["On a chair, feet on the floor", "On a chair, legs crossed", "Cross-legged on the floor", "Reclined or leaning back", "I change positions often"]
    },
    {
      id: "still_time",
      title: "How long do you usually sit before moving?",
      help: "Think about a typical work or study session.",
      options: ["Less than 30 minutes", "30–60 minutes", "1–2 hours", "More than 2 hours"]
    },
    {
      id: "discomfort",
      title: "How much neck, shoulder, or back discomfort have you had lately?",
      help: "Your own sense of it is enough. This does not affect your posture score.",
      scale: true
    },
    {
      id: "posture_feeling",
      title: "How does your upper-body posture feel to you?",
      help: "There is no right answer. Choose what feels closest.",
      options: ["Mostly upright", "A little rounded", "Quite rounded", "Not sure"]
    }
  ];

  var overlay = document.getElementById("screening");
  if (!overlay) return;
  var title = document.getElementById("screening-title");
  var help = document.getElementById("screening-help");
  var options = document.getElementById("screening-options");
  var next = document.getElementById("screening-next");
  var back = document.getElementById("screening-back");
  var carrier = document.querySelector(".screening-carrier");
  var answers = {};
  var step = 0;
  var priorFocus = null;

  function draw() {
    var question = questions[step];
    title.textContent = question.title;
    help.textContent = question.help;
    document.getElementById("screening-step-label").textContent =
      "QUESTION " + String(step + 1).padStart(2, "0") + " / " + String(questions.length).padStart(2, "0");
    document.getElementById("screening-progress-fill").style.width = ((step + 1) / questions.length * 100) + "%";
    back.disabled = step === 0;
    next.disabled = answers[question.id] === undefined;
    next.innerHTML = step === questions.length - 1 ? 'Start posture check <span>↗</span>' : 'Continue <span>→</span>';
    options.replaceChildren();
    if (question.scale) {
      var value = answers[question.id] === undefined ? 0 : answers[question.id];
      var readout = document.createElement("div");
      readout.className = "pain-readout";
      readout.innerHTML = '<strong>' + value + '</strong><span>/ 10</span>';
      var range = document.createElement("input");
      range.type = "range";
      range.min = "0";
      range.max = "10";
      range.step = "1";
      range.value = String(value);
      range.className = "pain-range";
      range.setAttribute("aria-label", "Discomfort level from 0 to 10");
      var ends = document.createElement("div");
      ends.className = "pain-ends";
      ends.innerHTML = "<span>None</span><span>Severe</span>";
      range.addEventListener("input", function () {
        answers[question.id] = Number(range.value);
        readout.firstElementChild.textContent = range.value;
        next.disabled = false;
      });
      options.append(readout, range, ends);
      return;
    }
    question.options.forEach(function (label, index) {
      var id = question.id + "-" + index;
      var choice = document.createElement("label");
      choice.className = "screening-choice";
      choice.htmlFor = id;
      choice.innerHTML = '<input id="' + id + '" type="radio" name="screening-answer" value="' + index + '"><span class="choice-dot"></span><span class="choice-label"></span><span class="choice-arrow" aria-hidden="true">↗</span>';
      choice.querySelector(".choice-label").textContent = label;
      var input = choice.querySelector("input");
      input.checked = answers[question.id] === index;
      input.addEventListener("change", function () {
        answers[question.id] = index;
        next.disabled = false;
        options.querySelectorAll(".screening-choice").forEach(function (node) { node.classList.remove("selected"); });
        choice.classList.add("selected");
      });
      if (input.checked) choice.classList.add("selected");
      options.appendChild(choice);
    });
  }

  function close() {
    overlay.classList.remove("is-open");
    carrier.classList.remove("walk-in");
    overlay.setAttribute("aria-hidden", "true");
    document.body.classList.remove("screening-open");
    if (priorFocus) priorFocus.focus();
  }

  function finish(skip) {
    if (!skip) {
      try {
        sessionStorage.setItem("upright-screening-v1", JSON.stringify({ answers: answers, completedAt: new Date().toISOString() }));
      } catch (error) {
        console.warn("Screening answers were not stored for this session.", error);
      }
    }
    window.location.href = "pages/dashboard.html?autostart=1&screened=" + (skip ? "0" : "1");
  }

  function open(event) {
    if (event) event.preventDefault();
    priorFocus = document.activeElement;
    answers = {};
    step = 0;
    draw();
    carrier.replaceChildren();
    var heroSkeleton = document.querySelector(".landing-visual .anatomy-figure");
    if (heroSkeleton) {
      var walkingSkeleton = heroSkeleton.cloneNode(true);
      walkingSkeleton.classList.add("screening-hero-figure");
      walkingSkeleton.setAttribute("aria-hidden", "true");
      carrier.appendChild(walkingSkeleton);
    }
    overlay.setAttribute("aria-hidden", "false");
    document.body.classList.add("screening-open");
    requestAnimationFrame(function () {
      overlay.classList.add("is-open");
      carrier.classList.add("walk-in");
      title.focus();
    });
  }

  document.querySelectorAll(".start-check").forEach(function (link) { link.addEventListener("click", open); });
  document.querySelector(".screening-close").addEventListener("click", close);
  document.getElementById("screening-skip").addEventListener("click", function () { finish(true); });
  back.addEventListener("click", function () { if (step > 0) { step -= 1; draw(); title.focus(); } });
  next.addEventListener("click", function () {
    if (answers[questions[step].id] === undefined) return;
    if (step < questions.length - 1) { step += 1; draw(); title.focus(); }
    else finish(false);
  });
  overlay.addEventListener("click", function (event) { if (event.target === overlay) close(); });
  document.addEventListener("keydown", function (event) {
    if (!overlay.classList.contains("is-open")) return;
    if (event.key === "Escape") close();
    if (event.key === "Enter" && event.target.tagName !== "INPUT") next.click();
  });
})();
