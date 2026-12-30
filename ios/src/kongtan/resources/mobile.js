
(function () {
  // 把表头文字写进每个单元格，CSS 才能做成“标签: 值”的卡片行
  document.querySelectorAll('table.task-table').forEach(function (t) {
    var heads = Array.prototype.map.call(t.querySelectorAll('thead th'),
      function (th) { return (th.textContent || '').trim(); });
    t.querySelectorAll('tbody tr').forEach(function (tr) {
      Array.prototype.forEach.call(tr.children, function (td, i) {
        if (!td.getAttribute('data-label')) {
          td.setAttribute('data-label', heads[i] || '');
        }
      });
    });
  });
})();
