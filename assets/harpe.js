document.addEventListener("DOMContentLoaded",()=>{
  const nodes=[...document.querySelectorAll(".reveal")];
  const reduce=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if(reduce||!("IntersectionObserver"in window)){
    nodes.forEach(n=>n.classList.add("show"));
  }else{
    nodes.forEach((n,i)=>n.style.setProperty("--reveal-delay",Math.min(i%4,3)*85+"ms"));
    const io=new IntersectionObserver(entries=>{
      entries.forEach(e=>{
        if(e.isIntersecting){e.target.classList.add("show");io.unobserve(e.target)}
      });
    },{threshold:.12,rootMargin:"0px 0px -36px 0px"});
    nodes.forEach(n=>io.observe(n));
  }
  const year=document.querySelector("[data-year]");
  if(year)year.textContent=new Date().getFullYear();
});