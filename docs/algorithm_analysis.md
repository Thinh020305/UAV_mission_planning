# Thuật toán chia miền và tối ưu thứ tự bằng GA

Tài liệu này mô tả các splitter, chiến lược chia requirement và phương án Genetic
Algorithm (GA) để tìm thứ tự chia có tổng chiều dài đường bay nhỏ.

## Bài toán chung

Section 3.2 nhận miền khảo sát P và danh sách yêu cầu diện tích `(id_i, a_i)`. Một splitter tạo hai vùng A, B với `Area(A)=target_area`, `Area(B)=Area(P)-target_area`. Mục tiêu là đạt yêu cầu diện tích và tạo vùng compact. Lỗ của miền gốc được giữ ngoài vùng phân công khi chạy PODE/NPD.

Trong mã, tất cả diện tích dùng m². `split()` trả `(first, second, info)`; `info` chứa sai số và kết quả kiểm tra. Các split kiểm tra tính hợp lệ, chồng lấn và `A ∪ B = P`, trước khi đệ quy.

Compactness đúng theo Equation (12) bài chính là `sqrt(Area(R))/Perimeter(R)`. Hình vuông có giá trị 0.25. Chu vi bao gồm cả biên lỗ. Chỉ số này được dùng để đánh giá đầu ra, không có nghĩa cả ba thuật toán đều tối ưu toàn cục cùng một objective.

## PODE — Hert–Lumelsky cải tiến

Nguồn [32] là Skorobogatov et al., 2021, DOI [10.1177/1729881421989551](https://doi.org/10.1177/1729881421989551). Project gọi package chính thức [GeorgySk/pode](https://github.com/GeorgySk/pode), phiên bản 0.4.10.

Polygon được biểu diễn bằng contour ngoài và các hole contours. Backend phân rã thành convex pieces bằng constrained Delaunay triangulation; tùy chọn được chọn ở đây tiếp tục gộp các tam giác kề nhau nếu hợp vẫn lồi (`joined_constrained_delaunay_triangles`). Sau đó dựng Region Adjacency Graph, định hướng đồ thị theo thứ tự xử lý, gán yêu cầu vào các phần lồi. Sweep/divide xử lý phần yêu cầu và phần dư, hợp các mảnh gắn với cùng yêu cầu.

PODE nhận requirements theo **tỷ lệ có tổng 1**, nên adapter đổi hai diện tích thành `target/Area(P)` và phần bù. Không dùng một phép cắt đứng tự viết thay thế thuật toán. Không khẳng định PODE phiên bản này thực hiện tìm kiếm compactness toàn cục. Cách tạo convex pieces ảnh hưởng hình dạng đường chia; đây là một lựa chọn triển khai cần công bố.

Điều kiện dừng: backend phân bổ xong cả hai requirements. Backend hỗ trợ non-convex và holes. Những chi tiết chính nằm trong package: `pode/pode.py::divide`, `to_graph`, `Graph.from_undirected`, `pode/utils.py`.

## NPD — bottom-up

Nguồn [39]: Skorobogatov, Calvo, Barrado, Salamí, *Compact Workspace Decomposition Based on a Bottom-Up Approach*, IEEE Access 2025, DOI [10.1109/ACCESS.2025.3525800](https://doi.org/10.1109/ACCESS.2025.3525800). Dùng mã chính thức [GeorgySk/npd](https://github.com/GeorgySk/npd) tại commit đã lưu trong README.

Các bước đã đối chiếu trực tiếp từ mã tác giả:

1. Với convex polygon không lỗ, backend gọi PDAN để chia.
2. Với non-convex polygon, tính khoảng cách Steiner `delta=sqrt(Area(P)/steiner_points_count)`; thêm điểm ở trong miền và trên các cạnh, bao gồm cạnh lỗ.
3. Tạo constrained Delaunay triangulation và quan hệ kề theo cạnh; mỗi triangle ban đầu là một chunk.
4. Lấy nhóm chunk có ít triangles nhất; ưu tiên source có compactness thấp nhất và chọn hàng xóm sao cho union compactness lớn nhất. Gộp từng cặp và lặp.
5. Khi mọi chunk có ít nhất 5 triangles, mã hiện tại có bước `swap_leaves` để cải thiện phân bố.
6. Điều kiện tìm chunk ban đầu trong source là `requirement - area <= 2*area - requirement >= 0`, tương đương `2r/3 <= area <= r`. Không rút gọn sai điều kiện này thành quy tắc gom ô tùy ý.
7. Gộp những chunk còn nhỏ, chọn chunk không là articulation sao cho **min(compactness(chunk), compactness(remainder))** lớn nhất.
8. Dời triangle giữa hai vùng rồi tinh chỉnh triangle biên để đạt đúng diện tích yêu cầu.

Backend yêu cầu target không quá nửa diện tích. Adapter chọn chia yêu cầu nhỏ hơn rồi đảo hai output khi target ban đầu lớn hơn nửa. `steiner_points_count=25` là tham số mô phỏng do project chọn, không phải tham số đã xác nhận của thí nghiệm bài chính. CLI cho phép đổi bằng `--steiner-points`.

Các module nguồn: `npd/npd.py`, `npd/nonconvex.py`, `npd/structures.py`. Constructor Partition ghi chi phí O(n²); không suy rộng con số này thành độ phức tạp tổng của toàn thuật toán. Mô phỏng dùng nguyên quy tắc của mã nguồn, chưa chứng minh mọi chi tiết commit 2026 trùng bản thí nghiệm 2025.

## PDAN — analytical decomposition

Nguồn [33]: Skorobogatov, Barrado, Salamí, *Multi-Robot Workspace Division Based on Compact Polygon Decomposition*, IEEE Access 2021, DOI [10.1109/ACCESS.2021.3134760](https://doi.org/10.1109/ACCESS.2021.3134760). Dùng mã chính thức [GeorgySk/pdan](https://github.com/GeorgySk/pdan), phiên bản 0.1.9.

PDAN nhận convex polygon không lỗ. Backend xét các cặp cạnh biên (`domain`, `countersegment`) khả thi theo yêu cầu diện tích. Nó tách phần diện tích đã được xác định bởi những đỉnh nằm giữa hai cạnh, rồi giải bài toán phần diện tích còn lại trong miền giới hạn bởi cặp cạnh. Công thức analytic được chia theo trường hợp: hai cạnh thẳng đứng, một cạnh thẳng đứng, các cạnh song song nghiêng, trường hợp tổng quát. `to_splitter` tính đoạn phân chia; `minimizing_split` đánh giá các contour ứng viên và chọn contour có perimeter nhỏ nhất theo `key=lambda first, second: first.length`.

Adapter luôn đưa target nhỏ hơn hoặc bằng nửa vào backend và giữ đúng ánh xạ output. Không dùng binary search theo góc cố định để giả làm PDAN. Tọa độ chuyển sang Fraction trước khi gọi; các số radical của nghiệm được chuyển float khi trở lại Shapely và kiểm tra sai số.

Trong thiết lập Section 3.2, PDAN chạy trên convex hull. Vì vậy nó có thể phân vùng cả phần nằm ngoài polygon gốc và các lỗ gốc. Hình mô phỏng thể hiện riêng những phần này. `extra_area = convex_hull.area - original.area` khi original nằm trong hull.

## Balanced Strategy — phần đóng góp của Section 3.2

Mỗi lần đệ quy:

1. Sắp yêu cầu diện tích giảm dần.
2. Khởi tạo hai nhóm và tổng diện tích bằng 0.
3. Đưa phần tử lớn nhất vào A; lần lượt đưa phần tử còn lại vào nhóm có tổng nhỏ hơn, khi hòa chọn B. Giữ thứ tự input giữa các yêu cầu bằng nhau. Tie là lựa chọn triển khai để khớp grouping minh họa Figure 2.
4. Split polygon với target bằng tổng yêu cầu nhóm A.
5. Đệ quy trên hai vùng và hai nhóm. Khi nhóm còn một UAV, giao toàn bộ vùng cho UAV đó.

Ví dụ Figure 2 với `(10,15,20,25,30)%`: nhóm A là `30+15=45%`; nhóm B là `25+20+10=55%`. Sau đó A chia 30/15; B chia 25/(20+10); cuối cùng chia 20/10. Unit test kiểm tra đúng danh tính các phần tử trong hai nhóm.

Greedy không phải tìm partition tối ưu; không thay bằng subset-sum. Tại mỗi node, mã kiểm tra lại diện tích và hợp hình học. Với n requirements dương, có n lá và n−1 lần split; chi phí bao gồm các splitter trên miền con, không mặc định là O(log n). Gom nhóm có chi phí O(k log k) cho node k requirements.

`NOT_ASSIGNED` có thể tham gia như một yêu cầu phụ để tổng diện tích khép kín, nhưng output role là UNASSIGNED và không được tính như UAV. Đây là lựa chọn của mô phỏng. Yêu cầu 0 trả vùng rỗng và không tạo node chia hình học vô nghĩa.

## Karmarkar-Karp — phương án đề xuất cách chia bổ sung

### Lý do đề xuất

Balanced Strategy xây dựng hai nhóm bằng greedy giảm dần: lấy phần tử lớn nhất vào
nhóm A, rồi đưa lần lượt phần tử còn lại vào nhóm có tổng nhỏ hơn. Cách này đơn giản
và tạo một định hướng trực tiếp trong Section 3.2, nhưng kết quả phụ thuộc thứ tự
chọn theo diện tích và có thể chưa cân bằng tốt nhất đối với nhiều tập yêu cầu.

Karmarkar-Karp là thuật toán differencing dùng một cấu trúc heap để liên tục nối hai
tổng lớn nhất rồi thay chúng bằng hiệu của hai tổng. Khi áp dụng để nhóm yêu cầu
diện tích UAV, thuật toán tạo hai tập chỉ mục có tổng tương đối gần nhau trước khi
gọi splitter. Phương án này không thay splitter PODE, NPD hoặc PDAN; nó chỉ thay quy
tắc quyết định các yêu cầu thuộc nhánh trái và nhánh phải của mỗi node phân rã.

Phương án được đặt tên mã là `karmarkar-karp` trong CLI và pipeline. Đây là
**IMPLEMENTATION_CHOICE** của project, không phải quy tắc được nêu trong Section 3.2
của paper.

### Mô hình bài toán

Cho node đang có tập yêu cầu:

```text
R = {(id_1, a_1), ..., (id_k, a_k)}
S = sum(a_i)
```

Cần tìm hai tập `A` và `B` sao cho:

```text
A ∪ B = R
A ∩ B = ∅
|sum(A) - sum(B)| nhỏ
```

Số mục tiêu gửi cho splitter tại node là:

```text
target = sum(a_i với i trong A)
```

Miền node được chia thành `first` và `second`; sau đó `first` chứa các yêu cầu trong
`A`, `second` chứa các yêu cầu trong `B`. Mỗi nhóm tiếp tục được xử lý cho đến khi
chỉ còn một yêu cầu dương.

### Giải thuật differencing

Với mỗi yêu cầu ban đầu `(id_i, a_i)`, tạo một heap entry:

```text
(-a_i, i, P_i, M_i)
```

Trong đó `P_i={i}` là tập chỉ mục mang dấu cộng, `M_i=∅` là tập chỉ mục mang dấu
trừ, còn `i` là tie-break theo thứ tự đầu vào.

Lặp khi heap còn ít nhất hai phần tử:

1. Lấy ra hai phần tử có trọng số lớn nhất.
2. Giả sử trọng số của phần tử thứ nhất là `w1 >= w2`.
3. Hợp tập dấu trừ của phần tử thứ hai vào tập dấu cộng của phần tử thứ nhất.
4. Hợp tập dấu cộng của phần tử thứ hai vào tập dấu trừ của phần tử thứ nhất.
5. Đưa hiệu `|w1-w2|` và hợp các tập chỉ mục mới trở lại heap.

Nếu `w2 > w1`, vai trò dấu cộng và dấu trừ được đảo tương ứng. Khi heap còn một
entry, tập chỉ mục trong thành phần dấu cộng tạo nhóm A và tập chỉ mục trong thành
phần dấu trừ tạo nhóm B.

Ví dụ với yêu cầu `(8,7,6,5,4)`, implementation trả về hai nhóm có tổng `16`
và `14` theo tổng 30:

```text
A = {7,5,4}, sum(A) = 16
B = {8,6},   sum(B) = 14
```

Sự khác nhau hai tổng là `2`, nhỏ hơn nhiều tập case xấu của greedy. Hai tập giữ
nguyên ánh xạ từ chỉ mục đến ID UAV.

Trong trường hợp heap cho kết quả chỉ có một tập không rỗng, implementation áp dụng
cách dự phòng tách danh sách đã sắp giảm dần ở giữa thành hai phần. Cách dự phòng
này bảo đảm hai nhóm không rỗng; nó không làm thay đổi bước chia đệ quy.

### Liên kết với đệ quy

Trong `karmarkar_karp_partition`:

1. Kiểm tra danh sách requirements bằng `check_requirements`.
2. Đưa yêu cầu diện tích bằng 0 vào kết quả dưới dạng `Polygon()` và loại khỏi node
   phân chia.
3. Với node còn nhiều hơn một yêu cầu dương:
   - gọi `karmarkar_karp_groups(reqs)`;
   - tính `target = sum(a_i for i in A)`;
   - gọi `splitter.split(region, target)`;
   - gọi `validate_partition` để kiểm tra diện tích, hợp và chồng lấn;
   - ghi trace với `method='karmarkar-karp'`;
   - đệ quy trên `(first, A)` và `(second, B)`.
4. Khi còn một yêu cầu dương, giao toàn miền node làm vùng duy nhất của UAV đó.

Trace lưu `node`, danh sách UAV, diện tích node, target và thông tin backend giống
các chiến lược khác. Vì vậy Karmarkar-Karp có thể được hiển thị bằng trace cây;
không cần sửa định dạng output GeoJSON hay metrics.

### So sánh với Balanced

| Tiêu chí | Balanced | Karmarkar-Karp |
|---|---|---|
| Quy tắc gom nhóm | Greedy sắp giảm dần và chọn tổng nhỏ hơn | Differencing hai tổng lớn nhất bằng heap |
| Tính cân bằng | Xấp xỉ tốt, không tối ưu subset-sum | Cố gắng giảm hiệu tổng theo nhiều tầng |
| Tie | Mô phỏng chọn B khi tổng bằng nhau | Tie `index` giữ thứ tự đầu vào ổn định |
| Chuẩn bị node | O(k log k) do sorting | O(k log k) do heapify và heap operations |
| Số node chia | `n-1` lần split cho `n` UAV dương | `n-1` lần split cho `n` UAV dương |
| Quan hệ với splitter | Không phụ thuộc PODE/NPD/PDAN | Không phụ thuộc PODE/NPD/PDAN |
| Vai trò trong paper | Balanced Strategy nêu trong Section 3.2 | Mở rộng đề xuất của project |

`O(k log k)` ở trên chỉ đo giai đoạn gom/chọn nhóm tại node kích thước `k`.
Tổng chi phí phụ thuộc vào chi phí của splitter và hình học mỗi node; tài liệu không
khẳng định Karmarkar-Karp làm giảm độ phức tạp của PODE, NPD hay PDAN.

### Độ phức tạp

Khi gom một node có `k` phần tử:

- Tạo heap: `O(k)`.
- Heap pop/push khác nhau: một vòng lặp có tối đa `k-1` lần.
- Mỗi pop/push có chi phí `O(log k)`.
- Thời gian gom nhóm: `O(k log k)`.
- Bộ nhớ: heap và hai tập chỉ mục dấu cộng/dấu trừ, tổng `O(k)`.

Trong cây đầy đủ, mỗi node chia luôn không làm thay đổi tổng số leaf; có tối đa
`n-1` lần gọi splitter cho `n` yêu cầu dương. Tổng thời gian phải cộng chi phí
hình học thực tế của từng lần `split`, vì chi phí đó khác nhau giữa backend PODE,
NPD và PDAN.

### Lợi ích, hạn chế và vị trí đánh giá

Lợi ích dự kiến là tạo hai tổng diện tích cân bằng hơn ở một số trường hợp, giảm khả
năng một nhánh quá lớn ngay từ lần chia đầu. Điều này có thể tạo trace phân rã cân
bằng hơn Balanced và cung cấp một phương án so sánh độc lập.

Lợi ích hình dạng và compactness không được suy ra trực tiếp từ cân bằng diện tích.
Karmarkar-Karp chỉ giải bài toán tách tập theo tổng; nó không tối ưu chu vi, không
xem xét ràng buộc lỗ và không tối ưu layout hình học toàn miền. Kết quả cuối vẫn phụ
thuộc hoàn toàn vào splitter.

Thuật toán Karmarkar-Karp cổ điển là heuristic mạnh cho partition number, nhưng
implementation ở đây không chạy CKK complete-karmarkar-karp. Nó không tìm tập con
phần tử bằng enumerate toàn bộ mọi partition và không bảo đảm tổng hai nhóm là tối ưu
toàn cục. Khi đa tập lớn, tập con tối ưu vẫn có thể nằm ngoài kết quả differencing.

Các yêu cầu cần được kiểm tra theo cùng quy tắc dữ liệu của project: ID không trùng,
diện tích hữu hạn và không âm, tổng yêu cầu bằng diện tích miền trong sai số cho phép.
Yêu cầu 0 được giữ trong mapping dưới dạng vùng rỗng nhưng không tham gia heap.
`NOT_ASSIGNED` vẫn có thể tham gia giống một phần tử yêu cầu; role của nó không được
tính như UAV.

Để đánh giá công bằng, ba chiến lược nên chạy cùng scenario, cùng algorithm/splitter,
cùng tham số và cùng dữ liệu đầu ra. Chỉ số Area Error, compactness, coverage và
runtime trong report hiện tại có thể dùng để so sánh; không nên suy ra Karmarkar-Karp
là phương án tốt nhất chỉ dựa trên sai khác tổng yêu cầu giữa hai nhóm.

### Mã liên quan

- `src/karmarkar_karp_strategy.py`: `karmarkar_karp_groups`,
  `karmarkar_karp_partition`, trace và kết quả.
- `src/partition_engine.py`: ánh xạ strategy sang hàm partition.
- `scripts/_cli.py`: lựa chọn `--strategy karmarkar-karp` và `--strategy all`.
- `tests/test_strategies.py`: test gom nhóm, vùng zero/NOT_ASSIGNED, tính hợp lệ và
  yêu cầu không hợp lệ khi chạy với ba chiến lược.

Một kiểm chứng tập trung đã xác nhận nhóm `(8,7,6,5,4)` cho hai tổng `16` và `14`,
mapping đệ quy giữ đủ ba requirement và mã nguồn compile thành công. Kiểm thử pytest
đầy đủ cần các package native PODE/PDAN tương thích interpreter hiện tại.

## Genetic Algorithm — tối ưu thứ tự chia theo kết quả path planning

### Mục tiêu

Balanced và Karmarkar-Karp quyết định cách gom requirements thành nhánh; GA giải một
bài toán khác: tìm thứ tự đưa các UAV/requirements vào phép chia tuần tự sao cho tổng
chiều dài đường bay sau path planning nhỏ nhất. Chromosome là một hoán vị của toàn bộ
ID trong `requirements`. Hoán vị này được dùng trực tiếp bởi
`partition_in_order`, không bị sắp xếp lại theo diện tích.

Với thứ tự `id_1, ..., id_n`, tại mỗi bước, splitter tách diện tích yêu cầu của UAV
hiện tại từ phần miền còn lại. UAV cuối cùng nhận phần miền còn lại. Vì vậy thay đổi
thứ tự có thể thay đổi hình học các vùng dù diện tích yêu cầu vẫn được giữ nguyên.
Mỗi lần split được kiểm tra bằng `validate_partition`.

### Fitness

Với mỗi chromosome, pipeline:

1. Tạo các vùng bằng phép chia theo đúng thứ tự chromosome.
2. Với từng requirement dương có kế hoạch bay, gọi
   `path_planning.plan_coverage_path(region, **path_planning_options[id])`.
3. Cộng giá trị `distance_m` trả về của các UAV:

```text
fitness(order) = sum(distance_m của từng UAV được lập đường bay)
```

GA tối thiểu hóa fitness. `path_planning_options` là mapping từ ID UAV sang tham số
riêng của `plan_coverage_path`, ví dụ `fleet_xy`, `sd`, `cd`, `speed`, `mfd`,
`obstacles` và `n_rotations`. `NOT_ASSIGNED` mặc định không chạy path planning, nhưng
vẫn nằm trong hoán vị và tham gia bước chia; có thể thay đổi danh sách bỏ qua bằng
`unplanned_ids`. Requirement diện tích 0 được giữ trong kết quả nhưng không tạo phép
chia hoặc đường bay.

Fitness chỉ tối thiểu hóa tổng chiều dài đường bay. GA không thêm penalty riêng cho
số lượt rẽ, thời gian bay hoặc cờ `exceeds_mfd`; những đại lượng đó không được cộng
vào objective hiện tại. Nếu cần tối ưu tiêu chí khác, phải thay đổi hàm fitness một
cách tường minh.

### Operators và tiến hóa quần thể

- **Khởi tạo:** quần thể có `population_size` hoán vị; cá thể đầu tiên giữ thứ tự
  requirements ban đầu, các cá thể tiếp theo được xáo trộn ngẫu nhiên.
- **Chọn cha mẹ:** tournament selection, mặc định đấu 3 cá thể và chọn cá thể có
  fitness thấp nhất.
- **Lai ghép:** Order Crossover (OX). Một đoạn liên tiếp của cha thứ nhất được giữ
  nguyên; các ID còn thiếu được điền theo thứ tự xuất hiện của cha thứ hai, đảm bảo
  con vẫn là hoán vị hợp lệ.
- **Đột biến:** với xác suất mặc định `0.2` cho mỗi cá thể con, chọn ngẫu nhiên hai
  vị trí và đổi chỗ chúng.
- **Tạo thế hệ ứng viên:** mỗi thế hệ tạo `population_size` cá thể con; ghép với
  quần thể hiện tại để tạo pool gấp đôi.
- **Chọn thế hệ tiếp theo:** giữ các cá thể tốt nhất chiếm 30% pool theo kích thước
  quần thể mục tiêu; lấy ngẫu nhiên phần còn lại từ các cá thể không thuộc nhóm tốt
  nhất. Phép làm tròn số lượng elite có thể khiến tỷ lệ xấp xỉ 30/70 khi quần thể nhỏ;
  với kích thước mặc định 50, số lượng là 15 elite và 35 cá thể chọn ngẫu nhiên.

Mặc định `population_size=50`, `generations=100`, `tournament_size=3` và
`mutation_rate=0.2`. Thứ tự được tạo ngẫu nhiên có seed tùy chọn để tái lập kết quả.
GA là heuristic stochastic; kết quả tốt nhất tìm được không phải chứng minh tối ưu
toàn cục.

### Lịch sử hội tụ và API

Sau khi đánh giá từng thế hệ, GA ghi fitness tốt nhất của chính thế hệ đó vào CSV.
File có đúng hai cột `iteration` và `length`; iteration bắt đầu từ 0, còn length là
tổng `distance_m` tốt nhất của thế hệ. CSV được ghi từng dòng trong quá trình chạy để
lịch sử vẫn có thể sử dụng nếu quá trình bị dừng giữa chừng.

API `genetic_algorithm(...)` nhận polygon, requirements, splitter,
`path_planning_options` và đường dẫn CSV. Kết quả trả về gồm `order`, `length`,
`history` và `csv_path`. Có thể truyền `path_planner` thay thế để kiểm thử hoặc cung
cấp một implementation tương thích; mặc định dùng `plan_coverage_path`.

Chi phí đánh giá phụ thuộc vào số cá thể và độ tốn kém của splitter/path planner.
Mỗi thế hệ đánh giá quần thể và các cá thể con; riêng một lần đánh giá sẽ chạy path
planning cho từng UAV được lập đường bay. Vì vậy tăng population hoặc số thế hệ làm
tăng số lần đánh giá route, không chỉ tăng chi phí phép toán trên chromosome.

### Mã liên quan và phạm vi

- `src/genetic_algorithm.py`: `partition_in_order`, `evaluate_order_length`,
  `order_crossover`, `swap_mutation`, `tournament_selection` và
  `genetic_algorithm`.
- `src/path_planning.py`: `plan_coverage_path`, trả `distance_m` làm thành phần
  fitness.
- `tests/test_genetic_algorithm.py`: kiểm tra tính hợp lệ của hoán vị, mutation,
  tournament, fitness theo chiều dài route và CSV theo thế hệ.

GA tối ưu **thứ tự chia tuần tự**, không thay thế hoặc tự chọn giữa PODE/NPD/PDAN.
So sánh GA cần cố định splitter, tham số path planning, scenario, seed và ngân sách
đánh giá; nếu không, chênh lệch kết quả có thể đến từ cấu hình thay vì thứ tự chia.

## Phạm vi kiểm chứng

Đã chạy cả ba splitter, Balanced và baseline Sequential trên một scenario thật. Các test bổ sung hình chữ nhật, lồi, lõm, chữ L, có lỗ, nhiều đỉnh, gần suy biến, yêu cầu không đều và MultiPolygon. Source gốc dùng Polygon; phân bổ qua nhiều component là extension của adapter, được đánh dấu trong trace. Những đầu vào không hợp lệ bị từ chối, không âm thầm `buffer(0)` hoặc lấp lỗ.
