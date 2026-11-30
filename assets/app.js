/* Ямигири — мелкие движения: снег, появление секций, параллакс луны. */
(function () {
	"use strict";

	document.documentElement.classList.add("js");

	var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

	/* ---------- шапка ---------- */
	var nav = document.querySelector(".nav");
	function onScroll() {
		if (nav) nav.classList.toggle("scrolled", window.scrollY > 40);
	}

	/* ---------- параллакс луны ---------- */
	var moon = document.querySelector(".moon");
	var orbit = document.querySelectorAll(".orbit");
	function parallax() {
		if (reduce || !moon) return;
		var y = window.scrollY;
		moon.style.transform = "translate(-50%,-50%) translateY(" + y * 0.12 + "px) scale(" + (1 + Math.min(y, 900) * 0.00006) + ")";
		for (var i = 0; i < orbit.length; i++) {
			orbit[i].style.marginTop = y * (0.06 + i * 0.03) + "px";
		}
	}

	var ticking = false;
	window.addEventListener("scroll", function () {
		if (ticking) return;
		ticking = true;
		window.requestAnimationFrame(function () {
			onScroll();
			parallax();
			ticking = false;
		});
	}, { passive: true });
	onScroll();
	parallax();

	/* ---------- появление секций ---------- */
	var revealables = document.querySelectorAll(".reveal");
	if ("IntersectionObserver" in window) {
		var io = new IntersectionObserver(function (entries) {
			entries.forEach(function (entry) {
				if (!entry.isIntersecting) return;
				var el = entry.target;
				var delay = parseInt(el.getAttribute("data-delay") || "0", 10);
				setTimeout(function () { el.classList.add("in"); }, delay);
				io.unobserve(el);
			});
		}, { rootMargin: "0px 0px -12% 0px", threshold: 0.12 });
		for (var i = 0; i < revealables.length; i++) io.observe(revealables[i]);
	} else {
		for (var j = 0; j < revealables.length; j++) revealables[j].classList.add("in");
	}

	/* ---------- разбивка заголовка на буквы ---------- */
	var title = document.querySelector(".hero h1");
	if (title && !reduce) {
		title.classList.add("is-split");
		var text = title.textContent.trim();
		title.textContent = "";
		text.split("").forEach(function (ch, idx) {
			var span = document.createElement("span");
			span.textContent = ch === " " ? "\u00a0" : ch;
			span.style.opacity = "0";
			span.style.transform = "translateY(40px) rotateX(-40deg)";
			span.style.transition = "opacity 1s cubic-bezier(.22,.61,.36,1) " + (0.12 + idx * 0.055) + "s, transform 1.1s cubic-bezier(.22,.61,.36,1) " + (0.12 + idx * 0.055) + "s";
			title.appendChild(span);
			requestAnimationFrame(function () {
				requestAnimationFrame(function () {
					span.style.opacity = "1";
					span.style.transform = "none";
				});
			});
		});
	}

	/* ---------- снег ---------- */
	var canvas = document.getElementById("snow");
	if (!canvas || reduce) return;

	var ctx = canvas.getContext("2d");
	var flakes = [];
	var w = 0, h = 0, dpr = 1;

	function resize() {
		dpr = Math.min(window.devicePixelRatio || 1, 2);
		w = window.innerWidth;
		h = window.innerHeight;
		canvas.width = Math.floor(w * dpr);
		canvas.height = Math.floor(h * dpr);
		canvas.style.width = w + "px";
		canvas.style.height = h + "px";
		ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
		build();
	}

	function build() {
		var count = Math.min(150, Math.round((w * h) / 16000));
		flakes.length = 0;
		for (var i = 0; i < count; i++) {
			flakes.push({
				x: Math.random() * w,
				y: Math.random() * h,
				r: 0.6 + Math.random() * 2.1,
				vy: 0.18 + Math.random() * 0.55,
				vx: -0.16 + Math.random() * 0.32,
				a: 0.18 + Math.random() * 0.5,
				ph: Math.random() * Math.PI * 2,
				sp: 0.3 + Math.random() * 0.9
			});
		}
	}

	var last = performance.now();
	function frame(now) {
		var dt = Math.min(48, now - last) / 16.67;
		last = now;

		ctx.clearRect(0, 0, w, h);
		for (var i = 0; i < flakes.length; i++) {
			var f = flakes[i];
			f.ph += 0.01 * f.sp * dt;
			f.x += (f.vx + Math.sin(f.ph) * 0.32) * dt;
			f.y += f.vy * dt;
			if (f.y > h + 6) { f.y = -6; f.x = Math.random() * w; }
			if (f.x < -8) f.x = w + 8;
			if (f.x > w + 8) f.x = -8;

			ctx.beginPath();
			ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
			ctx.fillStyle = "rgba(214,236,255," + f.a + ")";
			ctx.fill();
		}
		requestAnimationFrame(frame);
	}

	var rt;
	window.addEventListener("resize", function () {
		clearTimeout(rt);
		rt = setTimeout(resize, 180);
	});

	resize();
	requestAnimationFrame(frame);
})();
