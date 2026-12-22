"""본사 화면: 홈과 상품 목록. 상품 상세·회원 등급·장바구니·주문 화면은 shop_views.py에 있다."""

from django.db.models import Count, OuterRef, Q, Subquery, Sum
from django.shortcuts import get_object_or_404, render

from .models import Category, Product, Review, Stock, Store


def category_nav():
    """종류 필터에 보여 줄 종류와 판매 중인 상품 수(쿼리 1번)."""
    return Category.objects.annotate(active_count=Count("products", filter=Q(products__is_active=True))).order_by(
        "display_order"
    )


def home(request):
    context = {
        "product_count": Product.objects.filter(is_active=True).count(),
        "store_count": Store.objects.count(),
        "open_store_count": Store.objects.filter(is_open=True).count(),
        "review_count": Review.objects.count(),
        "categories": category_nav(),
    }
    return render(request, "catalog/home.html", context)


def product_list(request):
    """본사 상품 목록. ?category=<slug>로 종류를 고른다. 판매 중지 상품은 보여 주지 않는다(R1)."""
    products = Product.objects.filter(is_active=True).order_by("category__display_order", "name")
    selected = None
    slug = request.GET.get("category")
    if slug:
        selected = get_object_or_404(Category, slug=slug)
        products = products.filter(category=selected)
    # 행마다 따로 조회하지 않도록 종류와 재료를 미리 읽는다
    products = products.select_related("category").prefetch_related("ingredients")
    # 재고 합계는 영업 중인 매장만(R4). 요청마다 새로 계산한다(R7)
    open_stocks = Stock.objects.filter(product=OuterRef("pk"), store__is_open=True).values("product")
    products = products.annotate(open_stock=Subquery(open_stocks.annotate(total=Sum("quantity")).values("total")))
    # 별점은 숨김 리뷰를 뺀 합계와 개수를 구한다(R5). 재고와 따로 서브쿼리로 구해야 합계가 부풀지 않는다
    visible = Review.objects.filter(product=OuterRef("pk"), is_hidden=False).values("product")
    products = products.annotate(
        rating_total=Subquery(visible.annotate(total=Sum("rating")).values("total")),
        rating_count=Subquery(visible.annotate(count=Count("id")).values("count")),
    )
    context = {
        "products": products,
        "categories": category_nav(),
        "selected": selected,
    }
    return render(request, "catalog/product_list.html", context)
